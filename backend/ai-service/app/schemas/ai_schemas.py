"""Pydantic v2 API schemas for STAPlus AI Service."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

LeadPriority = Literal["VERY_HIGH", "HIGH", "MEDIUM", "LOW", "VERY_LOW"]
DealRiskLevel = Literal["HIGH_POTENTIAL", "MEDIUM_POTENTIAL", "AT_RISK"]
ImpactDirection = Literal["POSITIVE", "NEGATIVE", "NEUTRAL"]


class FeatureExplanation(BaseModel):
    featureName: str
    displayName: str
    featureValue: Any
    impactDirection: ImpactDirection
    importance: float = Field(..., description="Absolute contribution magnitude from SHAP / linear explainer")
    description: str


class LeadPredictionResponse(BaseModel):
    leadId: int
    conversionProbability: float = Field(..., ge=0.0, le=1.0)
    score: int = Field(..., ge=0, le=100)
    priority: LeadPriority
    predictionHorizonDays: int = 30
    modelVersion: str
    modelStatus: str
    explanations: list[FeatureExplanation]
    recommendedActions: list[str]
    predictedAt: str
    cached: bool = False


class LeadBatchPredictRequest(BaseModel):
    leadIds: list[int] = Field(..., min_length=1, max_length=50)
    forceRefresh: bool = False


class LeadBatchPredictResponse(BaseModel):
    predictions: list[LeadPredictionResponse]
    failedIds: list[int] = Field(default_factory=list)
    totalRequested: int
    totalSucceeded: int


class LeadRankingItem(BaseModel):
    leadId: int
    fullName: str
    company: str | None = None
    status: str
    source: str
    assignedUserId: int | None = None
    conversionProbability: float
    score: int
    priority: LeadPriority
    modelVersion: str
    modelStatus: str
    predictedAt: str
    topFactor: str | None = None


class LeadRankingResponse(BaseModel):
    content: list[LeadRankingItem]
    page: int
    size: int
    totalElements: int
    totalPages: int
    priorityDistribution: dict[str, int]


class DealPredictionResponse(BaseModel):
    dealId: int
    winProbability: float = Field(..., ge=0.0, le=1.0)
    winScore: int = Field(..., ge=0, le=100)
    riskLevel: DealRiskLevel
    amount: float
    expectedRevenue: float
    currency: str = "VND"
    predictionHorizonDays: int = 60
    modelVersion: str
    modelStatus: str
    explanations: list[FeatureExplanation]
    recommendedActions: list[str]
    predictedAt: str
    cached: bool = False


class DealBatchPredictRequest(BaseModel):
    dealIds: list[int] = Field(..., min_length=1, max_length=50)
    forceRefresh: bool = False


class DealBatchPredictResponse(BaseModel):
    predictions: list[DealPredictionResponse]
    failedIds: list[int] = Field(default_factory=list)
    totalRequested: int
    totalSucceeded: int


class ForecastDealSummary(BaseModel):
    dealId: int
    dealName: str
    stage: str
    owner: str | None = None
    customerId: int | None = None
    amount: float
    winProbability: float
    winScore: int
    expectedRevenue: float
    riskLevel: DealRiskLevel
    topFactor: str | None = None


class DealForecastResponse(BaseModel):
    totalActiveDeals: int
    totalPipelineValue: float
    weightedForecastValue: float
    aiExpectedRevenue: float
    wonDealsCount: int
    wonDealsValue: float
    currency: str = "VND"
    predictionHorizonDays: int = 60
    modelVersion: str
    modelStatus: str
    topPotentialDeals: list[ForecastDealSummary]
    atRiskDeals: list[ForecastDealSummary]
    probabilityDistribution: list[dict[str, Any]]
    generatedAt: str


class ModelSummaryItem(BaseModel):
    modelType: str
    activeVersion: str
    modelVersion: str
    modelAlgorithm: str
    modelStatus: str
    trainedAt: str
    datasetVersion: str
    predictionHorizonDays: int
    calibrationMethod: str
    availableVersions: list[str]


class ModelListResponse(BaseModel):
    aiEnabled: bool
    models: list[ModelSummaryItem]
