from aws_cdk import (
    Stack,
    RemovalPolicy,
    CfnOutput,
    aws_dynamodb as dynamodb,
    aws_lambda as _lambda,
    aws_apigateway as apigw,
    aws_s3 as s3,
    aws_cloudfront as cloudfront,
    aws_cloudfront_origins as origins,
    aws_wafv2 as wafv2
)
from constructs import Construct

class ClickOpsStack(Stack):

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # =====================================================================
        # 1. CAMADA DE BANCO DE DADOS (Amazon DynamoDB)
        # =====================================================================
        hits_table = dynamodb.Table(
            self, "ClickOpsHitsTable",
            partition_key=dynamodb.Attribute(name="id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY 
        )

        # =====================================================================
        # 2. CAMADA DE PROCESSAMENTO (AWS Lambda)
        # =====================================================================
        contador_lambda = _lambda.Function(
            self, "ClickOpsContadorLambda",
            runtime=_lambda.Runtime.PYTHON_3_10,
            handler="contador.handler",
            code=_lambda.Code.from_asset("lambda"),
            environment={
                "TABLE_NAME": hits_table.table_name
            }
        )
        
        hits_table.grant_read_write_data(contador_lambda)

        # =====================================================================
        # 3. CAMADA DE EXPOSIÇÃO (Amazon API Gateway)
        # =====================================================================
        api = apigw.RestApi(
            self, "ClickOpsApi",
            rest_api_name="ClickOps Contador Service",
            default_cors_preflight_options=apigw.CorsOptions(
                allow_origins=apigw.Cors.ALL_ORIGINS,
                allow_methods=apigw.Cors.ALL_METHODS
            )
        )

        hit_integration = apigw.LambdaIntegration(contador_lambda)
        api.root.add_method("POST", hit_integration)

        # =====================================================================
        # 4. CAMADA DE ARMAZENAMENTO ESTÁTICO (Amazon S3)
        # =====================================================================
        frontend_bucket = s3.Bucket(
            self, "ClickOpsFrontendBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True
        )

        # =====================================================================
        # 5. CAMADA DE SEGURANÇA E CDN (AWS WAF & Amazon CloudFront)
        # =====================================================================
        waf_bot_control = wafv2.CfnWebACL(
            self, "ClickOpsWafBotControl",
            default_action=wafv2.CfnWebACL.DefaultActionProperty(allow={}),
            scope="CLOUDFRONT",
            visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                cloud_watch_metrics_enabled=True,
                metric_name="ClickOpsWafMetrics",
                sampled_requests_enabled=True
            ),
            rules=[
                wafv2.CfnWebACL.RuleProperty(
                    name="AWSManagedRulesBotControlRuleSet",
                    priority=0,
                    statement=wafv2.CfnWebACL.StatementProperty(
                        managed_rule_group_statement=wafv2.CfnWebACL.ManagedRuleGroupStatementProperty(
                            vendor_name="AWS",
                            name="AWSManagedRulesBotControlRuleSet"
                        )
                    ),
                    override_action=wafv2.CfnWebACL.OverrideActionProperty(none={}),
                    visibility_config=wafv2.CfnWebACL.VisibilityConfigProperty(
                        cloud_watch_metrics_enabled=True,
                        metric_name="AWSManagedRulesBotControlRuleSetMetrics",
                        sampled_requests_enabled=True
                    )
                )
            ]
        )

        distribution = cloudfront.Distribution(
            self, "ClickOpsDistribution",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3Origin(frontend_bucket),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS
            ),
            web_acl_id=waf_bot_control.attr_arn
        )

        # =====================================================================
        # 6. OUTPUTS 
        # =====================================================================
        CfnOutput(self, "CloudFrontURL", value=distribution.distribution_domain_name)
        CfnOutput(self, "ApiGatewayURL", value=api.url)