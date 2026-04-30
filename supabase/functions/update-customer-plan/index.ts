import { serve } from "https://deno.land/std@0.168.0/http/server.ts"
import { LiteLLMRepository } from "./repository.ts"
import { DefaultPlanMapper } from "./strategy.ts"

const LITELLM_PROXY_URL = Deno.env.get("LITELLM_PROXY_URL");
const LITELLM_MASTER_KEY = Deno.env.get("LITELLM_MASTER_KEY");
const SUPABASE_SERVICE_ROLE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
const INTERNAL_AUTH_TOKEN = Deno.env.get("INTERNAL_AUTH_TOKEN");

serve(async (req) => {
  try {
    const authHeader = req.headers.get("Authorization");
    if (authHeader !== `Bearer ${SUPABASE_SERVICE_ROLE_KEY}`) {
      return new Response(JSON.stringify({ error: "Unauthorized" }), { status: 401 });
    }

    if (!LITELLM_PROXY_URL || !LITELLM_MASTER_KEY || !INTERNAL_AUTH_TOKEN) {
      throw new Error("Missing configuration environment variables.");
    }

    const { record } = await req.json();
    
    if (!record || !record.user_id || !record.name) {
       console.warn("Invalid payload received, skipping.");
       return new Response(JSON.stringify({ message: "Skipped: Invalid payload" }), { status: 200 });
    }

    const userId = record.user_id;
    const groupName = record.name;

    if (groupName === '_DELETED_') {
       console.log(`User ${userId} removed from group, assigning free plan.`);
    }
    
    const mapper = new DefaultPlanMapper();
    const budgetId = mapper.mapGroupToPlan(groupName);

    const repository = new LiteLLMRepository(
      LITELLM_PROXY_URL, 
      LITELLM_MASTER_KEY,
      INTERNAL_AUTH_TOKEN
    );
    const result = await repository.updateCustomerPlan(userId, budgetId);

    return new Response(JSON.stringify({ success: true, result }), {
      headers: { "Content-Type": "application/json" },
      status: 200,
    });
  } catch (error) {
    console.error("Error syncing with LiteLLM:", error);
    return new Response(JSON.stringify({ error: error.message }), {
      headers: { "Content-Type": "application/json" },
      status: 500,
    });
  }
})