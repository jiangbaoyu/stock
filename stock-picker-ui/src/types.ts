// 股票数据类型定义
export interface Stock {
  code: string;
  name: string;
  price: number;
  change: number;
  changePercent: number;
  pe: number;
  marketCap: number;
  volume: number;
  industry: string;
}

// 筛选条件类型
export interface FilterOptions {
  industry?: string;
  marketCapMin?: number;
  marketCapMax?: number;
  peMin?: number;
  peMax?: number;
  changePercentMin?: number;
  changePercentMax?: number;
  keyword?: string;
}

// 图表数据点
export interface ChartDataPoint {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

// API 响应类型
export interface ApiResponse<T> {
  success: boolean;
  data: T;
  message?: string;
}

// 基本面打分权重
export interface FundamentalWeights {
  // 成长性指标
  revenueGrowth: number;      // 营收增长率权重
  profitGrowth: number;       // 利润增长率权重
  // 盈利能力
  roe: number;                // ROE权重
  roa: number;                // ROA权重
  grossMargin: number;        // 毛利率权重
  netMargin: number;          // 净利率权重
  // 估值指标
  pe: number;                 // PE权重
  pb: number;                 // PB权重
  ps: number;                 // PS权重
  // 财务健康
  debtRatio: number;          // 负债率权重
  currentRatio: number;       // 流动比率权重
  // 附加分
  industry: number;           // 行业景气度权重
  moat: number;              // 护城河权重
}

// 选股池构成
export interface PoolComposition {
  coreStocks: number;         // 核心股数量（白马/龙头）
  growthStocks: number;        // 成长股数量
  valueStocks: number;        // 价值股数量
  cyclicalStocks: number;     // 周期股数量
  turnStocks: number;         // 困境反转股数量
}

// 技术参数配置
export interface TechnicalParams {
  // 趋势指标
  maShort: number;            // 短期均线
  maLong: number;             // 长期均线
  // 量能指标
  volumeMaDays: number;       // 均量线天数
  volumeRatioMin: number;     // 最小量比
  // 动量指标
  rsiPeriod: number;          // RSI周期
  rsiOversold: number;        // RSI超卖线
  rsiOverbought: number;      // RSI超买线
  // 形态识别
  supportPrice: number;       // 支撑价（相对于当前价）
  resistancePrice: number;    // 压力价（相对于当前价）
}

// 选股原则配置
export interface SelectionStrategy {
  name: string;               // 策略名称
  description: string;        // 策略描述
  fundamentalWeights: FundamentalWeights;
  poolComposition: PoolComposition;
  technicalParams: TechnicalParams;
  aiPrompt?: string;          // AI描述的选股思路
  aiGenerated?: boolean;       // 是否由AI生成
}

// AI分析请求
export interface AIAnalysisRequest {
  prompt: string;
  currentStrategy?: SelectionStrategy;
}

// AI分析响应
export interface AIAnalysisResponse {
  success: boolean;
  strategy?: SelectionStrategy;
  explanation?: string;
  error?: string;
}
