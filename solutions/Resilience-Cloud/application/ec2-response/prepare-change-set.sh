#!/usr/bin/env bash
set -euo pipefail
export AWS_PAGER=""
REGION=us-east-1
STACK=aits-resilience-ec2-incident-response
TEMPLATE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../infrastructure/AITS-Resilience-EC2-Incident-Response-V1.1.yaml"
TARGET="${1:-}"
PEER="${2:-}"
[[ "$TARGET" =~ ^i-[0-9a-f]{8,17}$ && "$PEER" =~ ^i-[0-9a-f]{8,17}$ && "$TARGET" != "$PEER" ]] || { echo "Usage: bash prepare-change-set.sh TARGET_INSTANCE_ID HEALTHY_PEER_INSTANCE_ID"; exit 1; }
command -v jq >/dev/null
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
[[ "$ACCOUNT_ID" =~ ^[0-9]{12}$ ]] || exit 1
redact_aws() { sed "s/${ACCOUNT_ID}/[ACCOUNT_ID]/g"; }
a() { aws --region "$REGION" "$@"; }
ensure() { if ! "$@" >/dev/null; then echo "Preflight failed: $*"; exit 1; fi; }
output() { jq -er --arg k "$2" '.Stacks[0].Outputs[] | select(.OutputKey==$k) | .OutputValue' <<<"$1"; }
main() {
  local cloud sentinel asgn tg vpc ops sec asg asgarn ec2 eni vol sg volume n health detector guard bucket param name create_id existing
  echo "Read-only live preflight followed by CREATE change set (not execution)."
  existing="$(a cloudformation list-stacks --query "StackSummaries[?StackName=='$STACK' && StackStatus!='DELETE_COMPLETE'].StackStatus" --output text)"
  [[ -z "$existing" || "$existing" == "None" ]] || { echo "Stack already exists ($existing); refusing to alter it."; exit 1; }
  cloud="$(a cloudformation describe-stacks --stack-name aits-cloudops-enterprise --output json)"
  sentinel="$(a cloudformation describe-stacks --stack-name sentinel-cloud-security --output json)"
  asgn="$(output "$cloud" AutoScalingGroup)"
  tg="$(output "$cloud" TargetGroupArn)"
  vpc="$(output "$cloud" VpcId)"
  ops="$(output "$cloud" AlertTopicArn)"
  sec="$(output "$sentinel" SecurityAlertTopicArn)"
  [[ "$ops" != "$sec" ]] || { echo "Operations and Security topics must differ."; exit 1; }
  asg="$(a autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$asgn" --output json)"
  ensure jq -e --arg t "$TARGET" --arg p "$PEER" --arg tg "$tg" '.AutoScalingGroups | length==1 and (.[0] | .MinSize==2 and .MaxSize==6 and .DesiredCapacity==2 and .TargetGroupARNs==[$tg] and ([.Instances[].InstanceId]|sort)==([$t,$p]|sort) and all(.Instances[]; .LifecycleState=="InService" and .HealthStatus=="Healthy"))' <<<"$asg"
  asgarn="$(jq -er '.AutoScalingGroups[0].AutoScalingGroupARN' <<<"$asg")"
  health="$(a elbv2 describe-target-health --target-group-arn "$tg" --output json)"
  ensure jq -e --arg t "$TARGET" --arg p "$PEER" '.TargetHealthDescriptions | ([.[].Target.Id]|sort)==([$t,$p]|sort) and all(.[]; .TargetHealth.State=="healthy")' <<<"$health"
  ec2="$(a ec2 describe-instances --instance-ids "$TARGET" "$PEER" --output json)"
  ensure jq -e --arg t "$TARGET" --arg p "$PEER" --arg v "$vpc" '[.Reservations[].Instances[]] | length==2 and all(.[]; .VpcId==$v and .State.Name=="running") and (map(select(.InstanceId==$t))[0] | (.NetworkInterfaces|length)==1 and (.BlockDeviceMappings|length)==1 and (.SecurityGroups|length)==1 and .MetadataOptions.HttpTokens=="required" and (.PublicIpAddress==null))' <<<"$ec2"
  eni="$(jq -er --arg t "$TARGET" '.Reservations[].Instances[]|select(.InstanceId==$t)|.NetworkInterfaces[0].NetworkInterfaceId' <<<"$ec2")"
  vol="$(jq -er --arg t "$TARGET" '.Reservations[].Instances[]|select(.InstanceId==$t)|.BlockDeviceMappings[0].Ebs.VolumeId' <<<"$ec2")"
  sg="$(jq -er --arg t "$TARGET" '.Reservations[].Instances[]|select(.InstanceId==$t)|.SecurityGroups[0].GroupId' <<<"$ec2")"
  ensure jq -e --arg p "$PEER" --arg sg "$sg" '.Reservations[].Instances[] | select(.InstanceId==$p) | ([.SecurityGroups[].GroupId] | index($sg)) != null' <<<"$ec2"
  n="$(a ec2 describe-network-interfaces --network-interface-ids "$eni" --output json)"
  ensure jq -e --arg t "$TARGET" --arg v "$vpc" --arg sg "$sg" '.NetworkInterfaces | length==1 and (.[0] | .VpcId==$v and .Attachment.InstanceId==$t and [.Groups[].GroupId]==[$sg])' <<<"$n"
  volume="$(a ec2 describe-volumes --volume-ids "$vol" --output json)"
  ensure jq -e --arg t "$TARGET" '.Volumes | length==1 and (.[0] | .Encrypted==true and .State=="in-use" and (.Attachments|length)==1 and .Attachments[0].InstanceId==$t)' <<<"$volume"
  ensure jq -e '.InstanceInformationList | length==1 and .[0].PingStatus=="Online"' <<<"$(a ssm describe-instance-information --filters "Key=InstanceIds,Values=$TARGET" --output json)"
  detector="$(a guardduty list-detectors --output json | jq -er '.DetectorIds|if length==1 then .[0] else error("Expected exactly one detector") end')"
  guard="$(a guardduty get-detector --detector-id "$detector" --output json)"
  ensure jq -e '.Status=="ENABLED"' <<<"$guard"
  bucket="aits-resilience-evidence-${ACCOUNT_ID}-us-east-1"
  ensure jq -e '.Status=="Enabled"' <<<"$(a s3api get-bucket-versioning --bucket "$bucket" --expected-bucket-owner "$ACCOUNT_ID" --output json)"
  ensure jq -e '.LocationConstraint==null' <<<"$(a s3api get-bucket-location --bucket "$bucket" --expected-bucket-owner "$ACCOUNT_ID" --output json)"
  ensure jq -e '.PublicAccessBlockConfiguration | .BlockPublicAcls and .IgnorePublicAcls and .BlockPublicPolicy and .RestrictPublicBuckets' <<<"$(a s3api get-public-access-block --bucket "$bucket" --expected-bucket-owner "$ACCOUNT_ID" --output json)"
  for topic in "$ops" "$sec"; do
    ensure jq -e '.Attributes | (.KmsMasterKeyId==null or .KmsMasterKeyId=="")' <<<"$(a sns get-topic-attributes --topic-arn "$topic" --output json)"
    ensure jq -e 'any(.Subscriptions[]; (.Protocol=="email" or .Protocol=="email-json") and .SubscriptionArn!="PendingConfirmation" and .SubscriptionArn!="Deleted")' <<<"$(a sns list-subscriptions-by-topic --topic-arn "$topic" --output json)"
  done
  echo "PASS: 2 healthy instances, ASG capacity 2/2/6, two healthy ALB targets, single approved ENI and encrypted volume, SSM online."
  echo "PASS: GuardDuty enabled, evidence bucket versioned and private, two existing SNS email destinations confirmed."
  printf 'Target: %s\nHealthy peer: %s\nENI: %s\nVolume: %s\nOriginal security group: %s\n' "$TARGET" "$PEER" "$eni" "$vol" "$sg"
  param="$(mktemp)"
  printf -v cleanup_command 'rm -f -- %q' "$param"
  trap "$cleanup_command" EXIT
  name="ec2-create-$(date -u +%Y%m%dT%H%M%SZ)"
  jq -n --arg t "$TARGET" --arg p "$PEER" --arg v "$vpc" --arg n "$eni" --arg vol "$vol" --arg sg "$sg" --arg asg "$asgn" --arg arn "$asgarn" --arg tg "$tg" --arg d "$detector" --arg b "$bucket" --arg ops "$ops" --arg sec "$sec" --arg start "$(date -u +%Y-%m-%dT%H:%M:%SZ)" '{TargetInstanceId:$t,HealthyPeerInstanceId:$p,VpcId:$v,TargetEniId:$n,TargetVolumeId:$vol,OriginalSecurityGroupId:$sg,AutoScalingGroupName:$asg,AutoScalingGroupArn:$arn,TargetGroupArn:$tg,DetectorId:$d,EvidenceBucketName:$b,OperationsTopicArn:$ops,SecurityTopicArn:$sec,ExerciseNotBeforeUtc:$start}|to_entries|map({ParameterKey:.key,ParameterValue:.value})' >"$param"
  a cloudformation validate-template --template-body "file://$TEMPLATE" --query Description --output text
  create_id="$(a cloudformation create-change-set --stack-name "$STACK" --change-set-name "$name" --change-set-type CREATE --template-body "file://$TEMPLATE" --parameters "file://$param" --capabilities CAPABILITY_IAM --query Id --output text)"
  echo "Created unexecuted change set: $name"
  a cloudformation wait change-set-create-complete --stack-name "$STACK" --change-set-name "$create_id"
  a cloudformation describe-change-set --stack-name "$STACK" --change-set-name "$create_id" --query 'Changes[].ResourceChange.{Action:Action,Resource:LogicalResourceId,Type:ResourceType}' --output table
  ensure jq -e '.Status=="CREATE_COMPLETE" and .ExecutionStatus=="AVAILABLE" and (.Changes|length)==16 and all(.Changes[];.ResourceChange.Action=="Add")' <<<"$(a cloudformation describe-change-set --stack-name "$STACK" --change-set-name "$create_id" --output json)"
  echo "PASS: CREATE change set contains 16 Add actions only."
  echo "Stack: $STACK"
  echo "Change set: $name"
  echo "STOP: Do not execute the change set until it has been reviewed."
}
main 2>&1 | redact_aws
