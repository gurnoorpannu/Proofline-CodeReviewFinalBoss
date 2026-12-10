# GCP trace (substitute for AWS)

The AWS account created for this run was suspended at signup, so the deploy trace runs on GCP. Two pieces are unchanged from the starter:
- **The workload** is the starter's Lambda handler, `aws/handler.py`, called through a small Cloud Run function wrapper.
- **The check** is the starter's verifier, `aws/deploy.py: verify_response`. It expects one delivered report, zero pending, the right commit and a request ID.

| Starter (AWS) | This run (GCP) |
| --- | --- |
| Lambda function, private | Cloud Run function (gen2), `--no-allow-unauthenticated` |
| GitHub OIDC → IAM role | GitHub OIDC → Workload Identity Federation → deploy service account |
| `aws/deploy.py smoke` in CI | `gcp/deploy.py smoke` in CI (plus the AWS smoke) |
| `deploy.py verify` (invoke + check) | `gcp/deploy.py verify` (`gcloud functions call` + the same check) |
| `deploy.py delete` | `gcp/deploy.py delete` |

## One-time setup

Run these once, signed in as the project owner. No key file is created.

```sh
P=proofline-bench; R=us-central1; REPO=gurnoorpannu/Proofline-CodeReviewFinalBoss
N=$(gcloud projects describe $P --format='value(projectNumber)')
gcloud services enable cloudfunctions.googleapis.com run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com iamcredentials.googleapis.com sts.googleapis.com --project $P
gcloud iam service-accounts create bench-deployer --project $P
gcloud iam service-accounts create bench-runtime --project $P
for role in roles/cloudfunctions.developer roles/run.admin roles/iam.serviceAccountUser roles/cloudbuild.builds.editor \
            roles/artifactregistry.writer roles/storage.admin roles/logging.viewer; do
  gcloud projects add-iam-policy-binding $P --member serviceAccount:bench-deployer@$P.iam.gserviceaccount.com --role $role --condition None -q >/dev/null
done
gcloud iam workload-identity-pools create github --location global --project $P
gcloud iam workload-identity-pools providers create-oidc repo --location global --workload-identity-pool github --project $P \
  --issuer-uri https://token.actions.githubusercontent.com \
  --attribute-mapping google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref \
  --attribute-condition "assertion.repository=='$REPO' && assertion.ref=='refs/heads/main'"
gcloud iam service-accounts add-iam-policy-binding bench-deployer@$P.iam.gserviceaccount.com --project $P \
  --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/projects/$N/locations/global/workloadIdentityPools/github/attribute.repository/$REPO"
gh variable set GCP_PROJECT --repo $REPO --body $P
gh variable set GCP_REGION --repo $REPO --body $R
gh variable set GCP_DEPLOY_SA --repo $REPO --body bench-deployer@$P.iam.gserviceaccount.com
gh variable set GCP_RUNTIME_SA --repo $REPO --body bench-runtime@$P.iam.gserviceaccount.com
gh variable set GCP_WIF_PROVIDER --repo $REPO --body projects/$N/locations/global/workloadIdentityPools/github/providers/repo
```

Only this repository's `main` branch can obtain the deploy identity. The runtime service account has no roles at all, because the function touches nothing outside its own memory.

## Deploy, verify, remove

```sh
gh workflow run gcp.yml --ref main -f operation=deploy
gh workflow run gcp.yml --ref main -f operation=delete
```

Save the workflow URL and the verified response, then delete the function. Facts from this deployment come from GCP. The two-site records in cases 04–06 remain synthetic snapshots.
