export class LiteLLMRepository {
  constructor(
    private baseUrl: string, 
    private masterKey: string,
    private internalAuthToken: string
  ) {}

  async updateCustomerPlan(userId: string, budgetId: string) {
    console.log(`Repository: Updating user ${userId} to budget ${budgetId}`);
    const res = await fetch(`${this.baseUrl}/customer/update`, {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${this.masterKey}`,
        'X-Internal-Auth': this.internalAuthToken,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ user_id: userId, budget_id: budgetId })
    });
    
    if (!res.ok) {
        const errorText = await res.text();
        throw new Error(`LiteLLM API Error (${res.status}): ${errorText}`);
    }
    return res.json();
  }
}