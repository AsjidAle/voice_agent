#!/usr/bin/env bash
# The AWS side of Reyoz: one EC2 server (Ubuntu 24.04, Intel/AMD or Graviton: the image follows the instance type),
# a data disk that outlives it, a fixed address (Elastic IP), a firewall, and daily snapshots of the disks.
# Run from your Mac with the AWS CLI logged in.
#
#   deploy/aws/provision.sh             DRY RUN (the default): checks the login, quotas, the instance type and every
#                                       permission (AWS's own --dry-run), and prints what would be made. Costs nothing.
#   DRY_RUN=0 deploy/aws/provision.sh   makes it all. From then on it costs money (deploy/aws/README.md, Costs).
#
# Settings (environment): AWS_PROFILE (reyoz), REGION (us-east-1), INSTANCE_TYPE (t4g.xlarge), DATA_GB (20),
# NAME (reyoz), PUBKEY (~/.ssh/reyoz-aws.pub), SSH_FROM (your current public IP /32).
set -euo pipefail
cd "$(dirname "$0")"
DRY_RUN=${DRY_RUN:-1}
export AWS_PROFILE=${AWS_PROFILE:-reyoz}
REGION=${REGION:-us-east-1}
TYPE=${INSTANCE_TYPE:-t4g.xlarge}
DATA_GB=${DATA_GB:-20}
ROOT_GB=${ROOT_GB:-20}
NAME=${NAME:-reyoz}
PUBKEY=${PUBKEY:-$HOME/.ssh/reyoz-aws.pub}
AWS="aws --region $REGION"
problems=0
say() { printf '%s\n' "$*"; }
bad() { say "  ✗ $*"; problems=$((problems + 1)); }
good() { say "  ✓ $*"; }

ec2() {  # ec2 <command> [args]: in a dry run AWS only checks the permission and answers DryRunOperation
  if [ "$DRY_RUN" = 1 ]; then
    local out
    if out=$($AWS ec2 "$@" --dry-run 2>&1) || grep -q DryRunOperation <<<"$out"; then
      grep -q DryRunOperation <<<"$out" && good "allowed: ec2 $1" || good "ec2 $1"
    else
      bad "ec2 $1: $(grep -o 'An error occurred.*' <<<"$out" | head -1)"
    fi
    return 0
  fi
  $AWS ec2 "$@"
}

say "Reyoz on AWS: $([ "$DRY_RUN" = 1 ] && echo 'DRY RUN, nothing is created' || echo 'CREATING RESOURCES')"
say "Profile $AWS_PROFILE · region $REGION · $TYPE · disks ${ROOT_GB} + ${DATA_GB} GB gp3 · name $NAME"

say "1. Login"
if ! ACCOUNT=$($AWS sts get-caller-identity --query Account --output text 2>/dev/null); then
  bad "the AWS CLI isn't logged in for profile $AWS_PROFILE: run 'aws configure --profile $AWS_PROFILE', then try again"
  exit 1
fi
good "account $ACCOUNT"

say "2. What the account allows"
ARCH=$($AWS ec2 describe-instance-types --instance-types "$TYPE" \
       --query 'InstanceTypes[0].ProcessorInfo.SupportedArchitectures[0]' --output text 2>/dev/null || echo x86_64)
[ "$ARCH" = arm64 ] && UARCH=arm64 || UARCH=amd64        # Graviton types run the arm64 image, the rest amd64
AMI=$($AWS ssm get-parameter --name "/aws/service/canonical/ubuntu/server/24.04/stable/current/$UARCH/hvm/ebs-gp3/ami-id" \
      --query Parameter.Value --output text 2>/dev/null) && good "Ubuntu 24.04 ($UARCH) image: $AMI" || bad "can't read the Ubuntu image id (ssm:GetParameter)"
AZS=$($AWS ec2 describe-instance-type-offerings --location-type availability-zone --filters "Name=instance-type,Values=$TYPE" \
      --query 'InstanceTypeOfferings[].Location' --output text 2>/dev/null || true)
[ -n "$AZS" ] && good "$TYPE is offered in: $AZS" || bad "$TYPE isn't offered in $REGION (or describe-instance-type-offerings isn't allowed)"
AZ=$(awk '{print $1}' <<<"$AZS")
VCPUS=$($AWS ec2 describe-instance-types --instance-types "$TYPE" --query 'InstanceTypes[0].VCpuInfo.DefaultVCpus' --output text 2>/dev/null || echo "?")
QUOTA=$($AWS service-quotas get-service-quota --service-code ec2 --quota-code L-1216C47A --query 'Quota.Value' --output text 2>/dev/null || echo "?")
if [ "$QUOTA" = "?" ] || [ "$VCPUS" = "?" ]; then
  bad "couldn't read the vCPU quota (servicequotas:GetServiceQuota); check Service Quotas > EC2 > Running On-Demand Standard instances"
elif awk "BEGIN{exit !($QUOTA >= $VCPUS)}"; then
  good "vCPU quota $QUOTA, the server needs $VCPUS"
else
  bad "vCPU quota is $QUOTA but $TYPE needs $VCPUS: request an increase (Service Quotas > EC2 > Running On-Demand Standard instances)"
fi
VPC=$($AWS ec2 describe-vpcs --filters Name=is-default,Values=true --query 'Vpcs[0].VpcId' --output text 2>/dev/null || echo None)
[ "$VPC" != "None" ] && good "default network (VPC) $VPC" || bad "no default VPC in $REGION: create one (VPC > Actions > Create default VPC)"
[ -f "$PUBKEY" ] && good "SSH key $PUBKEY" || bad "no SSH public key at $PUBKEY (ssh-keygen -t ed25519 -f ${PUBKEY%.pub})"
SSH_FROM=${SSH_FROM:-$(curl -fsS https://checkip.amazonaws.com 2>/dev/null | tr -d '[:space:]')/32}
good "SSH allowed only from $SSH_FROM"

say "3. Resources"
if [ "$DRY_RUN" = 1 ]; then
  ec2 import-key-pair --key-name "$NAME" --public-key-material "fileb://$PUBKEY"
  ec2 create-security-group --group-name "$NAME-web" --description "Reyoz: web and SSH" --vpc-id "$VPC"
  SG=$($AWS ec2 describe-security-groups --filters Name=vpc-id,Values="$VPC" Name=group-name,Values=default \
       --query 'SecurityGroups[0].GroupId' --output text 2>/dev/null || echo sg-00000000)
  KEYARG=(); $AWS ec2 describe-key-pairs --key-names "$NAME" >/dev/null 2>&1 && KEYARG=(--key-name "$NAME")   # not uploaded yet in a dry run
  ec2 run-instances --image-id "$AMI" --instance-type "$TYPE" ${KEYARG[@]+"${KEYARG[@]}"} --security-group-ids "$SG" \
      --placement "AvailabilityZone=$AZ" \
      --block-device-mappings "DeviceName=/dev/sda1,Ebs={VolumeSize=$ROOT_GB,VolumeType=gp3}" \
                              "DeviceName=/dev/sdf,Ebs={VolumeSize=$DATA_GB,VolumeType=gp3,DeleteOnTermination=false}"
  ec2 allocate-address --domain vpc
  say "  would also: open ports 80/443 to everyone and 22 to $SSH_FROM, tag the disks for daily snapshots (kept 7 days),"
  say "  attach the address, and pass bootstrap.sh as user data."
  say ""
  [ "$problems" = 0 ] && say "Dry run passed: run DRY_RUN=0 $0 to create it." || say "Dry run found $problems problem(s): fix them first."
  exit $(( problems > 0 ))
fi

[ "$problems" = 0 ] || { say "Fix the problems above first."; exit 1; }
$AWS ec2 describe-key-pairs --key-names "$NAME" >/dev/null 2>&1 \
  || $AWS ec2 import-key-pair --key-name "$NAME" --public-key-material "fileb://$PUBKEY" >/dev/null
SG=$($AWS ec2 describe-security-groups --filters Name=vpc-id,Values="$VPC" Name=group-name,Values="$NAME-web" \
     --query 'SecurityGroups[0].GroupId' --output text)
if [ "$SG" = "None" ]; then
  SG=$($AWS ec2 create-security-group --group-name "$NAME-web" --description "Reyoz: web and SSH" --vpc-id "$VPC" --query GroupId --output text)
  $AWS ec2 authorize-security-group-ingress --group-id "$SG" --ip-permissions \
    "IpProtocol=tcp,FromPort=80,ToPort=80,IpRanges=[{CidrIp=0.0.0.0/0}],Ipv6Ranges=[{CidrIpv6=::/0}]" \
    "IpProtocol=tcp,FromPort=443,ToPort=443,IpRanges=[{CidrIp=0.0.0.0/0}],Ipv6Ranges=[{CidrIpv6=::/0}]" \
    "IpProtocol=udp,FromPort=443,ToPort=443,IpRanges=[{CidrIp=0.0.0.0/0}],Ipv6Ranges=[{CidrIpv6=::/0}]" \
    "IpProtocol=tcp,FromPort=22,ToPort=22,IpRanges=[{CidrIp=$SSH_FROM}]" >/dev/null
fi
good "firewall $SG"
IID=$($AWS ec2 describe-instances --filters "Name=tag:Name,Values=$NAME" "Name=instance-state-name,Values=pending,running,stopping,stopped" \
      --query 'Reservations[0].Instances[0].InstanceId' --output text)
if [ "$IID" != "None" ]; then
  good "server $IID already exists: reusing it"
else
IID=$($AWS ec2 run-instances --image-id "$AMI" --instance-type "$TYPE" --key-name "$NAME" --security-group-ids "$SG" \
  --placement "AvailabilityZone=$AZ" --user-data file://bootstrap.sh --metadata-options HttpTokens=required \
  --block-device-mappings "DeviceName=/dev/sda1,Ebs={VolumeSize=$ROOT_GB,VolumeType=gp3,Encrypted=true}" \
                          "DeviceName=/dev/sdf,Ebs={VolumeSize=$DATA_GB,VolumeType=gp3,Encrypted=true,DeleteOnTermination=false}" \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=$NAME}]" \
                       "ResourceType=volume,Tags=[{Key=Name,Value=$NAME},{Key=Snapshots,Value=$NAME-daily}]" \
  --query 'Instances[0].InstanceId' --output text)
good "server $IID (starting)"
fi
$AWS ec2 wait instance-running --instance-ids "$IID"
ALLOC=$($AWS ec2 describe-addresses --filters "Name=tag:Name,Values=$NAME" --query 'Addresses[0].AllocationId' --output text)
if [ "$ALLOC" = "None" ]; then
  ALLOC=$($AWS ec2 allocate-address --domain vpc --tag-specifications "ResourceType=elastic-ip,Tags=[{Key=Name,Value=$NAME}]" \
          --query AllocationId --output text)
fi
$AWS ec2 associate-address --instance-id "$IID" --allocation-id "$ALLOC" >/dev/null
IP=$($AWS ec2 describe-addresses --allocation-ids "$ALLOC" --query 'Addresses[0].PublicIp' --output text)
good "fixed address $IP"
if ! ROLE=$($AWS iam get-role --role-name AWSDataLifecycleManagerDefaultRole --query Role.Arn --output text 2>/dev/null); then
  $AWS dlm create-default-role --resource-type snapshot >/dev/null
  ROLE=$($AWS iam get-role --role-name AWSDataLifecycleManagerDefaultRole --query Role.Arn --output text)
fi
DETAILS="{\"ResourceTypes\":[\"VOLUME\"],\"TargetTags\":[{\"Key\":\"Snapshots\",\"Value\":\"$NAME-daily\"}],\
\"Schedules\":[{\"Name\":\"daily\",\"CreateRule\":{\"Interval\":24,\"IntervalUnit\":\"HOURS\",\"Times\":[\"03:00\"]},\
\"RetainRule\":{\"Count\":7},\"CopyTags\":true}]}"
if $AWS dlm get-lifecycle-policies --target-tags "Snapshots=$NAME-daily" --query 'Policies[0].PolicyId' --output text 2>/dev/null | grep -q '^policy-'; then
  good "daily disk snapshots already set up"
else
  for try in 1 2 3 4 5 6; do          # a new IAM role takes a few seconds to be usable
    $AWS dlm create-lifecycle-policy --execution-role-arn "$ROLE" --description "$NAME daily disk snapshots" --state ENABLED \
      --policy-details "$DETAILS" >/dev/null 2>&1 && break
    [ "$try" = 6 ] && { bad "couldn't set up the daily snapshots: run this script again in a minute"; break; }
    sleep 10
  done
  [ "$problems" = 0 ] && good "daily disk snapshots at 03:00 UTC, kept 7 days"
fi
say ""
say "Done. The server prepares itself for about 10 minutes (bootstrap.sh). Then:"
say "  1. Cloudflare DNS: aws.reyoz.com  A  $IP  (DNS only, grey cloud)"
say "  2. SITE_NAMES=\"aws.reyoz.com\" deploy/aws/deploy.sh ubuntu@$IP   (once bootstrap has finished)"
say "  Next steps: deploy/aws/README.md"
