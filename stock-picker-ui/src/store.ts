import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { Stock, FilterOptions, SelectionStrategy } from './types';

interface StockStore {
  // 股票列表
  stocks: Stock[];
  filteredStocks: Stock[];
  setStocks: (stocks: Stock[]) => void;
  setFilteredStocks: (stocks: Stock[]) => void;

  // 筛选条件
  filters: FilterOptions;
  setFilters: (filters: FilterOptions) => void;

  // 自选股
  favorites: string[];
  toggleFavorite: (stockCode: string) => void;

  // 选中的股票
  selectedStock: Stock | null;
  setSelectedStock: (stock: Stock | null) => void;

  // 加载状态
  loading: boolean;
  setLoading: (loading: boolean) => void;

  // 选股策略
  strategies: SelectionStrategy[];
  activeStrategyId: string | null;
  setActiveStrategyId: (id: string | null) => void;
  addStrategy: (strategy: SelectionStrategy) => void;
  updateStrategy: (id: string, strategy: Partial<SelectionStrategy>) => void;
  deleteStrategy: (id: string) => void;
  getActiveStrategy: () => SelectionStrategy | undefined;

  // 设置面板显示状态
  settingsVisible: boolean;
  setSettingsVisible: (visible: boolean) => void;

  // 筛选股票
  applyFilters: () => void;
}

// 默认选股策略
const defaultStrategy: SelectionStrategy = {
  name: '稳健成长策略',
  description: '平衡成长性与估值，适合中长期投资',
  fundamentalWeights: {
    revenueGrowth: 15,
    profitGrowth: 15,
    roe: 20,
    roa: 10,
    grossMargin: 5,
    netMargin: 5,
    pe: 10,
    pb: 5,
    ps: 5,
    debtRatio: 5,
    currentRatio: 5,
    industry: 0,
    moat: 0,
  },
  poolComposition: {
    coreStocks: 3,
    growthStocks: 4,
    valueStocks: 2,
    cyclicalStocks: 1,
    turnStocks: 0,
  },
  technicalParams: {
    maShort: 5,
    maLong: 20,
    volumeMaDays: 5,
    volumeRatioMin: 1.2,
    rsiPeriod: 14,
    rsiOversold: 30,
    rsiOverbought: 70,
    supportPrice: -0.05,
    resistancePrice: 0.05,
  },
  aiGenerated: false,
};

export const useStockStore = create<StockStore>()(
  persist(
    (set, get) => ({
      stocks: [],
      filteredStocks: [],
      setStocks: (stocks) => set({ stocks, filteredStocks: stocks }),
      setFilteredStocks: (stocks) => set({ filteredStocks: stocks }),

      filters: {},
      setFilters: (filters) => {
        set({ filters });
        get().applyFilters();
      },

      favorites: [],
      toggleFavorite: (stockCode) => {
        const { favorites } = get();
        const newFavorites = favorites.includes(stockCode)
          ? favorites.filter(code => code !== stockCode)
          : [...favorites, stockCode];
        set({ favorites: newFavorites });
      },

      selectedStock: null,
      setSelectedStock: (stock) => set({ selectedStock: stock }),

      loading: false,
      setLoading: (loading) => set({ loading }),

      strategies: [defaultStrategy],
      activeStrategyId: defaultStrategy.name,
      setActiveStrategyId: (id) => set({ activeStrategyId: id }),
      addStrategy: (strategy) => {
        const { strategies } = get();
        set({ strategies: [...strategies, strategy] });
      },
      updateStrategy: (id, updates) => {
        const { strategies } = get();
        const newStrategies = strategies.map(s =>
          s.name === id ? { ...s, ...updates } : s
        );
        set({ strategies: newStrategies });
      },
      deleteStrategy: (id) => {
        const { strategies, activeStrategyId } = get();
        const newStrategies = strategies.filter(s => s.name !== id);
        const newActiveId = activeStrategyId === id ? null : activeStrategyId;
        set({ strategies: newStrategies, activeStrategyId: newActiveId });
      },
      getActiveStrategy: () => {
        const { strategies, activeStrategyId } = get();
        return strategies.find(s => s.name === activeStrategyId);
      },

      settingsVisible: false,
      setSettingsVisible: (visible) => set({ settingsVisible: visible }),

      applyFilters: () => {
        const { stocks, filters } = get();
        let filtered = [...stocks];

        // 关键词搜索
        if (filters.keyword) {
          const keyword = filters.keyword.toLowerCase();
          filtered = filtered.filter(
            stock =>
              stock.code.toLowerCase().includes(keyword) ||
              stock.name.toLowerCase().includes(keyword)
          );
        }

        // 行业筛选
        if (filters.industry) {
          filtered = filtered.filter(stock => stock.industry === filters.industry);
        }

        // 市值筛选
        if (filters.marketCapMin !== undefined) {
          filtered = filtered.filter(stock => stock.marketCap >= filters.marketCapMin!);
        }
        if (filters.marketCapMax !== undefined) {
          filtered = filtered.filter(stock => stock.marketCap <= filters.marketCapMax!);
        }

        // 市盈率筛选
        if (filters.peMin !== undefined) {
          filtered = filtered.filter(stock => stock.pe >= filters.peMin!);
        }
        if (filters.peMax !== undefined) {
          filtered = filtered.filter(stock => stock.pe <= filters.peMax!);
        }

        // 涨跌幅筛选
        if (filters.changePercentMin !== undefined) {
          filtered = filtered.filter(stock => stock.changePercent >= filters.changePercentMin!);
        }
        if (filters.changePercentMax !== undefined) {
          filtered = filtered.filter(stock => stock.changePercent <= filters.changePercentMax!);
        }

        set({ filteredStocks: filtered });
      },
    }),
    {
      name: 'stock-picker-storage',
      partialize: (state) => ({
        favorites: state.favorites,
        strategies: state.strategies,
        activeStrategyId: state.activeStrategyId,
      }),
    }
  )
);
