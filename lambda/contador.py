import json
import os
import boto3
from botocore.exceptions import ClientError

# Inicializa o cliente do DynamoDB
dynamodb = boto3.resource('dynamodb')

# Pega o nome da tabela injetado pelo CDK nas variáveis de ambiente
table_name = os.environ.get('TABLE_NAME')
table = dynamodb.Table(table_name)

def handler(event, context):
    # Cabeçalhos CORS essenciais para permitir que o navegador (Frontend) aceite a resposta da API Gateway
    headers = {
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type',
        'Access-Control-Allow-Methods': 'OPTIONS,POST'
    }

    try:
        # Transação Atômica: Soma +1 na chave de partição (PK) "id": "hits"
        response = table.update_item(
            Key={
                'id': 'hits'
            },
            UpdateExpression='ADD quantidade :inc',
            ExpressionAttributeValues={
                ':inc': 1
            },
            ReturnValues='UPDATED_NEW' # Garante que o banco devolva o número já atualizado
        )
        
        # Extrai o novo valor total após a soma
        novo_total = int(response['Attributes']['quantidade'])

        # Retorno de sucesso (HTTP 200) para o API Gateway
        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps({'total': novo_total})
        }

    except ClientError as e:
        print(f"Erro de integridade ou acesso ao banco: {e}")
        return {
            'statusCode': 500,
            'headers': headers,
            'body': json.dumps({'erro': 'Falha no servidor ao processar o clique.'})
        }