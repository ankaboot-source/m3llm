# LiteLLM Budget Tiers Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Configure LiteLLM to enforce tiered budgets and rate limits using virtual token costs.

**Architecture:** Add `budget_list` and update `model_info` costs in the YAML configuration.

**Tech Stack:** LiteLLM (Proxy), YAML

---

### Task 1: Update Model Costs to Virtual Rates

**Files:**
- Modify: `/home/cyber/Desktop/m3llm/litellm/config-litellm.yaml`

**Step 1: Update all `model_info` costs to $0.000001**
Change the `input_cost_per_token` and `output_cost_per_token` for all models (lines 10-11, 21-22, 32-33, 43-44, 54-55) to:
```yaml
    model_info:
      input_cost_per_token: 0.000001
      output_cost_per_token: 0.000001
```

### Task 2: Define Budget Tiers

**Files:**
- Modify: `/home/cyber/Desktop/m3llm/litellm/config-litellm.yaml`

**Step 1: Add the `budget_list` section**
Insert after the `model_list` section:
```yaml
budget_list:
  - budget_id: "free"
    max_budget: 0.10            # ~100k tokens daily trial
    budget_duration: "1d"       # Resets daily
    rpm_limit: 5
    tpm_limit: 10000

  - budget_id: "prestige"
    max_budget: 5.50            # 17 TND value (~5.5M tokens)
    budget_duration: "30d"      # Resets monthly
    rpm_limit: 15
    tpm_limit: 45000
```

### Task 3: Set Default Budget

**Files:**
- Modify: `/home/cyber/Desktop/m3llm/litellm/config-litellm.yaml`

**Step 1: Ensure new users default to the free tier**
Verify line 67:
```yaml
litellm_settings:
  max_end_user_budget_id: "free"
```

### Task 4: Verification

**Step 1: Validate YAML syntax**
Run: `python3 -c 'import yaml; yaml.safe_load(open("/home/cyber/Desktop/m3llm/litellm/config-litellm.yaml"))'`
Expected: No errors.
