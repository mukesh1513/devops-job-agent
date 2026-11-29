# Resume and LinkedIn action guide

This is the honest, high-leverage version. No invented numbers.

## What is already strong

- Azure Pipelines + multi-stage YAML + approval gates
- Docker + Kubernetes/AKS + Ingress/Application Gateway
- Terraform + Ansible + Python/Bash/PowerShell
- Azure Monitor + Log Analytics + Application Insights + RCA
- ServiceNow + production support
- Azure OpenAI/AIOps exposure
- Google Cloud Professional DevOps Engineer certification

## The main problem

The resume lists responsibilities, not outcomes. Recruiters scan for scope and impact.

### Rewrite pattern

`Action + what you built + scale + measurable result`

Bad: "Designed and maintained CI/CD pipelines."

Better: "Designed and maintained multi-stage Azure Pipelines for 3 environments, cutting release handoff from 2 days to 4 hours."

Only use the second version if the numbers are true.

## Metrics to collect this week

Fill these in `job-agent/profile/metrics.json` only after checking your records:

| Key | Question to answer |
| --- | --- |
| `deploy_time_reduction` | How long did a deployment take before vs after? |
| `manual_effort_reduction` | How many manual steps/hours were removed? |
| `mttr_reduction` | What was the average incident resolution time before vs after? |
| `pipelines_count` | How many pipelines do you own? |
| `clusters_count` | How many AKS clusters/environments? |
| `services_count` | How many services/apps are deployed through your pipelines? |
| `release_frequency` | How often do you release now vs before? |

If you do not have exact numbers, use defensible ranges and say "approximately" in interviews. Never fabricate.

## Specific bullet upgrades

Use these as templates, then replace the bracketed parts with real facts.

### LTIMindtree

- "Designed and maintained [N] multi-stage Azure Pipelines across Dev, UAT, and Production, using approval gates and reusable YAML templates; reduced deployment effort by [X]%."
- "Deployed and operated [N] containerized services on AKS with Application Gateway and Ingress, including readiness/liveness probes and rollback procedures."
- "Built Terraform and Ansible automation for [what], removing [N] manual steps per release and reducing configuration drift."
- "Owned observability for [N] services using Azure Monitor, Log Analytics, and Application Insights; led RCA for [N] production incidents and cut MTTR by [X]%."
- "Integrated an AIOps platform with ServiceNow for event correlation and noise suppression, reducing alert volume by [X]% for [N] enterprise clients."
- "Deployed Azure OpenAI models and prompt/fine-tuning workflows for event correlation, improving anomaly-detection precision by [X]%."

### Empasys

- "Completed structured training across 10+ IT domains (OS, networking, storage, databases), then applied it to [specific production task]."
- "Designed a global IT architecture with HA/DR, including [RTO/RPO or failover detail]."
- "Configured AIOps monitoring and event-management workflows for [N] clients, supporting problem management across [scope]."

### Triad Square

- "Documented [N] infrastructure changes and software-update workflows for HCL Technologies, reducing onboarding time for new engineers by [X]%."
- "Built runbooks for [specific system], cutting repeated escalation effort by [X]%."

## Skills to add (with proof, not just keywords)

Priority order for the current market:

1. **Helm** - package one of your AKS deployments as a chart.
2. **ArgoCD / GitOps** - deploy a small app from a Git repo to AKS.
3. **GitHub Actions** - mirror one Azure Pipeline in GitHub Actions.
4. **Prometheus + Grafana** - add metrics and a dashboard to a sample service.
5. **Azure Landing Zones / Bicep** - document a small landing-zone design.
6. **FinOps** - add cost controls and tagging to the AKS project.
7. **LLMOps / RAG / MCP** - extend the AIOps story with a small RAG or agent demo.

Do not add a skill to the resume until you can answer a 5-minute interview question about it.

## GitHub portfolio (create this week)

Pin three repos:

1. `terraform-aks-platform` - VNet, AKS, ACR, Application Gateway, remote state, modules.
2. `azure-pipelines-devops` - multi-stage YAML, approvals, Docker build, AKS deploy, rollback.
3. `k8s-gitops-demo` - Helm chart + ArgoCD + Prometheus/Grafana.

Each README should have: problem, architecture diagram, commands, trade-offs, and what you would improve.

## LinkedIn

Headline:

```text
Azure DevOps Engineer | AKS | Terraform | Kubernetes | CI/CD | Azure Monitor
```

About section:

```text
DevOps Engineer with 3+ years of experience building CI/CD pipelines, running
Kubernetes/AKS workloads, and automating Azure infrastructure with Terraform
and Ansible. I own production observability and incident response, and I have
hands-on experience integrating Azure OpenAI and AIOps into enterprise operations.

Google Cloud Certified - Professional DevOps Engineer.
Open to DevOps, SRE, and Platform roles in Bengaluru, Hyderabad, Chennai, Pune,
and remote India.
```

Add the GitHub link, the GCP certification, and the three pinned projects.

## ATS checklist

- One page, single column, no tables/text boxes/icons.
- Standard headings: Summary, Skills, Experience, Certifications, Education.
- File name: `Mukeshkannan_M_DevOps_Engineer.pdf`.
- Use the exact job title in the summary.
- Include both spelled-out and abbreviated keywords: `Azure Kubernetes Service (AKS)`, `CI/CD`, `Infrastructure as Code (Terraform)`.
- No photo, age, marital status, or full street address.
- Keep phone/email/LinkedIn in the header as plain text.

## The 2023-2024 employment gap

Your resume shows Jan 2022 - Dec 2022, then Jun 2024 - Jul 2025, then Aug 2025 - present. Interviewers will notice the gap. Do not hide it and do not invent an employer.

Prepare a 20-30 second answer with three parts:

1. **What happened** - one factual sentence (study, certification, family responsibility, health, or job search).
2. **What you did with the time** - the Google Cloud certifications are useful here, plus any structured learning.
3. **Why you are ready now** - point to your current LTIMindtree work and the production ownership you have today.

Example structure, only if true:

```text
I took a planned career break from January 2023 to May 2024 for [real reason].
During that time I completed [real certification or study], and I returned to a
production-facing role at Empasys in June 2024. Since then I have owned [real work],
and I am now looking for a role with deeper platform ownership.
```

Keep it short, calm, and forward-looking. Do not over-explain or apologise repeatedly.

## Interview story bank

Write five stories with Situation, Task, Action, Result:

1. A CI/CD pipeline you designed or fixed.
2. An AKS deployment or outage you troubleshot.
3. A Terraform/Ansible automation that removed manual work.
4. A production incident you owned end to end.
5. An AIOps/LLM integration and how you measured its value.

For each, prepare: the baseline, the action, the measurable result, and what you would do differently.
