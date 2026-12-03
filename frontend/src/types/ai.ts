export type LeadAiPriority = "VERY_HIGH" | "HIGH" | "MEDIUM" | "LOW" | "VERY_LOW";
export type FeatureImpactDirection = "POSITIVE" | "NEGATIVE" | "NEUTRAL";

export interface AiFeatureExplanation {
    featureName: string;
    displayName: string;
    featureValue: string | number | boolean | null;
    impactDirection: FeatureImpactDirection;
    importance: number;
    description: string;
}

export interface LeadAiPrediction {
    leadId: number;
    conversionProbability: number;
    score: number;
    priority: LeadAiPriority;
    predictionHorizonDays: number;
    modelVersion: string;
    modelStatus: string;
    explanations: AiFeatureExplanation[];
    recommendedActions: string[];
    predictedAt: string;
    cached: boolean;
}

export interface LeadAiRankingItem {
    leadId: number;
    fullName: string;
    company?: string | null;
    status: string;
    source: string;
    assignedUserId?: number | null;
    conversionProbability: number;
    score: number;
    priority: LeadAiPriority;
    modelVersion: string;
    modelStatus: string;
    predictedAt: string;
    topFactor?: string | null;
}

export interface LeadAiRankingResponse {
    content: LeadAiRankingItem[];
    page: number;
    size: number;
    totalElements: number;
    totalPages: number;
    priorityDistribution: Record<LeadAiPriority, number>;
}
