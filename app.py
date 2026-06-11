#!/usr/bin/env python3
import os
import aws_cdk as cdk
from clickops_stack import ClickOpsStack

app = cdk.App()

# É obrigatório definir a região como us-east-1 para o WAF associado ao CloudFront funcionar
ClickOpsStack(app, "ClickOpsStack",
    env=cdk.Environment(
        account=os.getenv('CDK_DEFAULT_ACCOUNT'), 
        region='us-east-1'
    )
)

app.synth()