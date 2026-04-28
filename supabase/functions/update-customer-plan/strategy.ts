export interface PlanMapperStrategy {
  mapGroupToPlan(groupName: string): string;
}

export class DefaultPlanMapper implements PlanMapperStrategy {
  mapGroupToPlan(groupName: string): string {
    if (groupName === 'Prestige') {
      return 'prestige';
    }
    return 'free';
  }
}