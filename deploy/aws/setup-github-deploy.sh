#!/usr/bin/env bash
# The AWS side of deploying from GitHub Actions (.github/workflows/deploy.yml). Run once from your Mac; safe to rerun.
#
#   1. the server gets a role that lets AWS Systems Manager run commands on it (no SSH needed for deploys)
#   2. a private S3 bucket for the release files GitHub uploads (kept 90 days)
#   3. GitHub's OIDC identity provider, so a workflow can get short-lived AWS credentials (no AWS keys in GitHub)
#   4. the role the deploy workflow assumes: only from this repository's `production` environment (by its permanent
#      ids, see SUBJECT), and only allowed
#      to upload releases to that bucket and run commands on this one server
#
# Settings (environment): AWS_PROFILE (reyoz), REGION (us-east-1), REPO (AsjidAle/voice_agent), NAME (reyoz), and
# SUBJECT: exactly what GitHub puts in its token's "sub" for the production environment. GitHub now includes the
# account's and repository's permanent ids (owner@id/repo@id), so a deleted and re-created repository with the same
# name isn't trusted. To read it: a failed run's AssumeRoleWithWebIdentity event in CloudTrail (userName).
set -euo pipefail
export AWS_PROFILE=${AWS_PROFILE:-reyoz}
REGION=${REGION:-us-east-1}
REPO=${REPO:-AsjidAle/voice_agent}
NAME=${NAME:-reyoz}
SUBJECT=${SUBJECT:-"repo:AsjidAle@106756756/voice_agent@1458090580:environment:production"}
AWS="aws --region $REGION"
say() { printf '%s\n' "$*"; }

ACCOUNT=$($AWS sts get-caller-identity --query Account --output text)
IID=$($AWS ec2 describe-instances --filters "Name=tag:Name,Values=$NAME" "Name=instance-state-name,Values=running,stopped" \
      --query 'Reservations[0].Instances[0].InstanceId' --output text)
[ "$IID" != "None" ] || { say "No server tagged Name=$NAME: run provision.sh first"; exit 1; }
BUCKET="$NAME-deploy-$ACCOUNT"
say "Account $ACCOUNT · region $REGION · server $IID · repo $REPO"

# 1. The server's role: Systems Manager only.
if ! aws iam get-role --role-name "$NAME-server" >/dev/null 2>&1; then
  aws iam create-role --role-name "$NAME-server" --description "Reyoz server: lets Systems Manager run deploy commands" \
    --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
  aws iam attach-role-policy --role-name "$NAME-server" --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
fi
if ! aws iam get-instance-profile --instance-profile-name "$NAME-server" >/dev/null 2>&1; then
  aws iam create-instance-profile --instance-profile-name "$NAME-server" >/dev/null
  aws iam add-role-to-instance-profile --instance-profile-name "$NAME-server" --role-name "$NAME-server"
  sleep 10                                    # a new instance profile takes a moment to be usable
fi
if [ "$($AWS ec2 describe-instances --instance-ids "$IID" --query 'Reservations[0].Instances[0].IamInstanceProfile.Arn' --output text)" = "None" ]; then
  for try in 1 2 3 4 5; do
    $AWS ec2 associate-iam-instance-profile --instance-id "$IID" --iam-instance-profile Name="$NAME-server" >/dev/null && break
    sleep 10
  done
fi
say "✓ server role $NAME-server (Systems Manager)"

# 2. The release bucket: private, encrypted, releases expire after 90 days.
if ! aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  if [ "$REGION" = us-east-1 ]; then
    aws s3api create-bucket --bucket "$BUCKET" --region "$REGION" >/dev/null
  else
    aws s3api create-bucket --bucket "$BUCKET" --region "$REGION" --create-bucket-configuration LocationConstraint="$REGION" >/dev/null
  fi
fi
aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-lifecycle-configuration --bucket "$BUCKET" --lifecycle-configuration \
  '{"Rules":[{"ID":"old-releases","Status":"Enabled","Filter":{"Prefix":"releases/"},"Expiration":{"Days":90}}]}' >/dev/null
say "✓ release bucket s3://$BUCKET (private, 90 days)"

# 3. GitHub's OIDC identity provider.
OIDC="arn:aws:iam::$ACCOUNT:oidc-provider/token.actions.githubusercontent.com"
if ! aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$OIDC" >/dev/null 2>&1; then
  aws iam create-open-id-connect-provider --url https://token.actions.githubusercontent.com \
    --client-id-list sts.amazonaws.com --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1 >/dev/null
fi
say "✓ GitHub OIDC provider"

# 4. The role the deploy workflow assumes: this repository's production environment only.
TRUST=$(cat <<JSON
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Federated":"$OIDC"},
 "Action":"sts:AssumeRoleWithWebIdentity","Condition":{
  "StringEquals":{"token.actions.githubusercontent.com:aud":"sts.amazonaws.com",
                  "token.actions.githubusercontent.com:sub":"$SUBJECT"}}}]}
JSON
)
PERMS=$(cat <<JSON
{"Version":"2012-10-17","Statement":[
 {"Sid":"Releases","Effect":"Allow","Action":["s3:PutObject","s3:GetObject"],"Resource":"arn:aws:s3:::$BUCKET/releases/*"},
 {"Sid":"RunOnTheServer","Effect":"Allow","Action":"ssm:SendCommand","Resource":[
   "arn:aws:ec2:$REGION:$ACCOUNT:instance/$IID","arn:aws:ssm:$REGION::document/AWS-RunShellScript"]},
 {"Sid":"FollowTheCommand","Effect":"Allow","Action":["ssm:GetCommandInvocation","ssm:ListCommandInvocations",
   "ssm:DescribeInstanceInformation"],"Resource":"*"}]}
JSON
)
if aws iam get-role --role-name "$NAME-github-deploy" >/dev/null 2>&1; then
  aws iam update-assume-role-policy --role-name "$NAME-github-deploy" --policy-document "$TRUST"
else
  aws iam create-role --role-name "$NAME-github-deploy" --description "GitHub Actions deploys of $REPO (production environment)" \
    --max-session-duration 3600 --assume-role-policy-document "$TRUST" >/dev/null
fi
aws iam put-role-policy --role-name "$NAME-github-deploy" --policy-name deploy --policy-document "$PERMS"
ROLE_ARN=$(aws iam get-role --role-name "$NAME-github-deploy" --query Role.Arn --output text)
say "✓ deploy role $ROLE_ARN"

say "Waiting for the server to check in with Systems Manager…"
for i in $(seq 1 30); do
  st=$($AWS ssm describe-instance-information --filters "Key=InstanceIds,Values=$IID" --query 'InstanceInformationList[0].PingStatus' --output text 2>/dev/null || true)
  [ "$st" = Online ] && break
  sleep 10
done
say "Systems Manager: ${st:-not yet} (if not Online: ssh in and run 'sudo snap restart amazon-ssm-agent')"
say ""
say "For .github/workflows/deploy.yml: role $ROLE_ARN · bucket $BUCKET · server $IID · region $REGION"
