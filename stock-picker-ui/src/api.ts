import type { Stock, ChartDataPoint, ApiResponse } from './types';

// 模拟股票池数据
const mockStockPool: Stock[] = [
  { code: '600519', name: '贵州茅台', price: 1680.50, change: 12.30, changePercent: 0.74, pe: 35.2, marketCap: 21000, volume: 12000, industry: '食品饮料' },
  { code: '000858', name: '五粮液', price: 145.20, change: -2.15, changePercent: -1.46, pe: 28.5, marketCap: 5600, volume: 85000, industry: '食品饮料' },
  { code: '601318', name: '中国平安', price: 42.80, change: 0.85, changePercent: 2.03, pe: 12.3, marketCap: 7800, volume: 250000, industry: '金融' },
  { code: '600036', name: '招商银行', price: 32.50, change: 0.45, changePercent: 1.40, pe: 8.5, marketCap: 8200, volume: 180000, industry: '金融' },
  { code: '000333', name: '美的集团', price: 62.80, change: -0.90, changePercent: -1.41, pe: 14.2, marketCap: 4400, volume: 95000, industry: '家电' },
  { code: '000651', name: '格力电器', price: 35.60, change: 0.30, changePercent: 0.85, pe: 9.8, marketCap: 2010, volume: 120000, industry: '家电' },
  { code: '601888', name: '中国中免', price: 85.20, change: 3.50, changePercent: 4.28, pe: 28.6, marketCap: 1760, volume: 45000, industry: '旅游' },
  { code: '002594', name: '比亚迪', price: 268.50, change: 8.90, changePercent: 3.43, pe: 32.5, marketCap: 7800, volume: 88000, industry: '汽车' },
  { code: '600660', name: '福耀玻璃', price: 38.50, change: 0.85, changePercent: 2.26, pe: 18.2, marketCap: 1000, volume: 35000, industry: '汽车' },
  { code: '600900', name: '长江电力', price: 24.80, change: -0.15, changePercent: -0.60, pe: 22.5, marketCap: 6000, volume: 45000, industry: '公用事业' },
  { code: '300750', name: '宁德时代', price: 185.60, change: 5.20, changePercent: 2.88, pe: 28.8, marketCap: 8100, volume: 92000, industry: '电池' },
  { code: '002475', name: '立讯精密', price: 32.80, change: 1.20, changePercent: 3.80, pe: 26.5, marketCap: 2320, volume: 110000, industry: '电子' },
  { code: '600030', name: '中信证券', price: 22.50, change: 0.65, changePercent: 2.98, pe: 15.8, marketCap: 3350, volume: 320000, industry: '金融' },
  { code: '601012', name: '隆基绿能', price: 28.90, change: -0.80, changePercent: -2.70, pe: 35.2, marketCap: 2200, volume: 150000, industry: '光伏' },
  { code: '300274', name: '阳光电源', price: 85.60, change: 2.30, changePercent: 2.76, pe: 42.8, marketCap: 1270, volume: 65000, industry: '光伏' },
  { code: '000001', name: '平安银行', price: 10.85, change: 0.15, changePercent: 1.40, pe: 5.8, marketCap: 2100, volume: 520000, industry: '金融' },
  { code: '600276', name: '恒瑞医药', price: 48.50, change: 1.80, changePercent: 3.85, pe: 45.2, marketCap: 3100, volume: 28000, industry: '医药' },
  { code: '000661', name: '长春高新', price: 135.20, change: 3.50, changePercent: 2.66, pe: 28.5, marketCap: 550, volume: 15000, industry: '医药' },
  { code: '603259', name: '药明康德', price: 68.50, change: -2.10, changePercent: -2.97, pe: 25.6, marketCap: 1610, volume: 42000, industry: '医药' },
  { code: '002415', name: '海康威视', price: 32.60, change: 0.50, changePercent: 1.56, pe: 16.8, marketCap: 3030, volume: 78000, industry: '电子' },
];

// 模拟图表数据生成器
function generateChartData(basePrice: number, days: number = 30): ChartDataPoint[] {
  const data: ChartDataPoint[] = [];
  let price = basePrice;
  const now = new Date();

  for (let i = days; i >= 0; i--) {
    const date = new Date(now);
    date.setDate(date.getDate() - i);

    const volatility = (Math.random() - 0.48) * 0.04; // 略微上涨趋势
    const open = price;
    const close = price * (1 + volatility);
    const high = Math.max(open, close) * (1 + Math.random() * 0.02);
    const low = Math.min(open, close) * (1 - Math.random() * 0.02);
    const volume = Math.floor(Math.random() * 200000) + 50000;

    data.push({
      date: date.toISOString().split('T')[0],
      open: Number(open.toFixed(2)),
      high: Number(high.toFixed(2)),
      low: Number(low.toFixed(2)),
      close: Number(close.toFixed(2)),
      volume,
    });

    price = close;
  }

  return data;
}

// API 服务类
class StockApiService {
  // 获取股票池列表
  async getStockPool(): Promise<ApiResponse<Stock[]>> {
    // 模拟网络延迟
    await new Promise(resolve => setTimeout(resolve, 300));

    return {
      success: true,
      data: mockStockPool,
    };
  }

  // 获取股票历史数据
  async getStockChart(stockCode: string): Promise<ApiResponse<ChartDataPoint[]>> {
    await new Promise(resolve => setTimeout(resolve, 200));

    const stock = mockStockPool.find(s => s.code === stockCode);
    if (!stock) {
      return {
        success: false,
        data: [],
        message: '股票不存在',
      };
    }

    return {
      success: true,
      data: generateChartData(stock.price),
    };
  }

  // 获取行业列表
  getIndustries(): string[] {
    return Array.from(new Set(mockStockPool.map(s => s.industry)));
  }
}

export const stockApi = new StockApiService();
