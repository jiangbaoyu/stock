import type { SelectionStrategy, FundamentalWeights, PoolComposition, TechnicalParams, AIAnalysisResponse } from './types';

// AI 系统提示词
const SYSTEM_PROMPT = `你是一位专业的股票投资策略专家。用户将描述他们的选股思路，你需要分析并生成完整的选股策略配置。

请根据用户的选股思路，生成符合以下结构的 JSON 对象：

{
  "fundamentalWeights": {
    "revenueGrowth": 数字 (0-30),
    "profitGrowth": 数字 (0-30),
    "roe": 数字 (0-30),
    "roa": 数字 (0-20),
    "grossMargin": 数字 (0-15),
    "netMargin": 数字 (0-15),
    "pe": 数字 (0-25),
    "pb": 数字 (0-20),
    "ps": 数字 (0-15),
    "debtRatio": 数字 (0-15),
    "currentRatio": 数字 (0-15),
    "industry": 数字 (0-20),
    "moat": 数字 (0-20)
  },
  "poolComposition": {
    "coreStocks": 数字 (0-10),
    "growthStocks": 数字 (0-10),
    "valueStocks": 数字 (0-10),
    "cyclicalStocks": 数字 (0-10),
    "turnStocks": 数字 (0-10)
  },
  "technicalParams": {
    "maShort": 数字 (1-60),
    "maLong": 数字 (1-250),
    "volumeMaDays": 数字 (1-60),
    "volumeRatioMin": 数字 (0.5-5),
    "rsiPeriod": 数字 (1-30),
    "rsiOversold": 数字 (10-40),
    "rsiOverbought": 数字 (60-90),
    "supportPrice": 数字 (-0.5-0),
    "resistancePrice": 数字 (0-0.5)
  }
}

注意事项：
1. 基本面权重的总和应该接近 100
2. 选股池构成的总和应该是合理的股票数量（通常 5-15 只）
3. 根据用户提到的投资风格（价值/成长/技术等）调整各指标的权重
4. 技术参数应该与用户的技术分析偏好匹配
5. 只返回 JSON 格式，不要有其他文字说明
6. 所有数字必须是整数或一位小数`;

// AI 服务类
class AIService {
  private apiKey: string | null = null;

  constructor() {
    // 从 localStorage 获取 API Key
    this.apiKey = localStorage.getItem('claude_api_key');
  }

  // 设置 API Key
  setApiKey(key: string) {
    this.apiKey = key;
    localStorage.setItem('claude_api_key', key);
  }

  // 获取 API Key
  getApiKey(): string | null {
    return this.apiKey;
  }

  // 是否已配置
  isConfigured(): boolean {
    return !!this.apiKey && this.apiKey.length > 0;
  }

  // 调用 Claude API
  async analyzePrompt(prompt: string): Promise<AIAnalysisResponse> {
    if (!this.isConfigured()) {
      return {
        success: false,
        error: '请先配置 Claude API Key',
      };
    }

    try {
      const response = await fetch('https://api.anthropic.com/v1/messages', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'x-api-key': this.apiKey!,
          'anthropic-version': '2023-06-01',
        },
        body: JSON.stringify({
          model: 'claude-3-haiku-20240307',
          max_tokens: 2048,
          system: SYSTEM_PROMPT,
          messages: [
            {
              role: 'user',
              content: `请根据以下选股思路生成策略配置：\n\n${prompt}`,
            },
          ],
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        console.error('Claude API 错误:', data);
        return {
          success: false,
          error: data.error?.message || 'AI 分析失败',
        };
      }

      // 解析 AI 返回的 JSON
      const content = data.content?.[0]?.text || '';
      const jsonMatch = content.match(/\{[\s\S]*\}/);

      if (!jsonMatch) {
        return {
          success: false,
          error: 'AI 返回的格式不正确',
        };
      }

      const strategyData = JSON.parse(jsonMatch[0]);

      // 构建完整的策略对象
      const strategy: SelectionStrategy = {
        name: `AI策略 ${Date.now()}`,
        description: prompt,
        fundamentalWeights: strategyData.fundamentalWeights,
        poolComposition: strategyData.poolComposition,
        technicalParams: strategyData.technicalParams,
        aiPrompt: prompt,
        aiGenerated: true,
      };

      return {
        success: true,
        strategy,
        explanation: content,
      };
    } catch (error) {
      console.error('AI 分析错误:', error);
      return {
        success: false,
        error: error instanceof Error ? error.message : '未知错误',
      };
    }
  }

  // 生成策略（用于模拟）
  generateMockStrategy(prompt: string): SelectionStrategy {
    // 根据提示词关键词生成不同的策略
    const lowerPrompt = prompt.toLowerCase();

    let fundamentalWeights: FundamentalWeights;
    let poolComposition: PoolComposition;
    let technicalParams: TechnicalParams;

    // 根据关键词调整权重
    if (lowerPrompt.includes('价值') || lowerPrompt.includes('低pe') || lowerPrompt.includes('低估值')) {
      fundamentalWeights = {
        revenueGrowth: 8,
        profitGrowth: 8,
        roe: 20,
        roa: 12,
        grossMargin: 5,
        netMargin: 5,
        pe: 18,
        pb: 12,
        ps: 5,
        debtRatio: 0,
        currentRatio: 2,
        industry: 0,
        moat: 5,
      };
      poolComposition = {
        coreStocks: 5,
        growthStocks: 2,
        valueStocks: 4,
        cyclicalStocks: 1,
        turnStocks: 0,
      };
      technicalParams = {
        maShort: 20,
        maLong: 60,
        volumeMaDays: 20,
        volumeRatioMin: 1.0,
        rsiPeriod: 14,
        rsiOversold: 25,
        rsiOverbought: 75,
        supportPrice: -0.10,
        resistancePrice: 0.10,
      };
    } else if (lowerPrompt.includes('成长') || lowerPrompt.includes('高增长') || lowerPrompt.includes('景气度')) {
      fundamentalWeights = {
        revenueGrowth: 20,
        profitGrowth: 18,
        roe: 15,
        roa: 8,
        grossMargin: 6,
        netMargin: 6,
        pe: 8,
        pb: 5,
        ps: 4,
        debtRatio: 5,
        currentRatio: 0,
        industry: 5,
        moat: 0,
      };
      poolComposition = {
        coreStocks: 2,
        growthStocks: 6,
        valueStocks: 1,
        cyclicalStocks: 0,
        turnStocks: 0,
      };
      technicalParams = {
        maShort: 5,
        maLong: 20,
        volumeMaDays: 5,
        volumeRatioMin: 1.5,
        rsiPeriod: 14,
        rsiOversold: 35,
        rsiOverbought: 70,
        supportPrice: -0.03,
        resistancePrice: 0.03,
      };
    } else if (lowerPrompt.includes('技术') || lowerPrompt.includes('均线') || lowerPrompt.includes('成交量')) {
      fundamentalWeights = {
        revenueGrowth: 10,
        profitGrowth: 10,
        roe: 15,
        roa: 10,
        grossMargin: 5,
        netMargin: 5,
        pe: 15,
        pb: 10,
        ps: 5,
        debtRatio: 5,
        currentRatio: 5,
        industry: 0,
        moat: 5,
      };
      poolComposition = {
        coreStocks: 3,
        growthStocks: 4,
        valueStocks: 2,
        cyclicalStocks: 1,
        turnStocks: 0,
      };
      technicalParams = {
        maShort: 5,
        maLong: 20,
        volumeMaDays: 5,
        volumeRatioMin: 1.3,
        rsiPeriod: 14,
        rsiOversold: 30,
        rsiOverbought: 70,
        supportPrice: -0.05,
        resistancePrice: 0.05,
      };
    } else {
      // 默认均衡策略
      fundamentalWeights = {
        revenueGrowth: 12,
        profitGrowth: 13,
        roe: 18,
        roa: 10,
        grossMargin: 6,
        netMargin: 6,
        pe: 12,
        pb: 8,
        ps: 4,
        debtRatio: 5,
        currentRatio: 6,
        industry: 0,
        moat: 0,
      };
      poolComposition = {
        coreStocks: 4,
        growthStocks: 5,
        valueStocks: 1,
        cyclicalStocks: 0,
        turnStocks: 0,
      };
      technicalParams = {
        maShort: 5,
        maLong: 20,
        volumeMaDays: 5,
        volumeRatioMin: 1.3,
        rsiPeriod: 14,
        rsiOversold: 30,
        rsiOverbought: 70,
        supportPrice: -0.03,
        resistancePrice: 0.03,
      };
    }

    return {
      name: `AI策略 ${Date.now()}`,
      description: prompt,
      fundamentalWeights,
      poolComposition,
      technicalParams,
      aiPrompt: prompt,
      aiGenerated: true,
    };
  }
}

export const aiService = new AIService();
