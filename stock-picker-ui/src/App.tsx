import { useState, useEffect } from 'react';
import { Layout, Button, Space, Card, Row, Col, Statistic, Typography, Tag } from 'antd';
import { ReloadOutlined, StarOutlined, SettingOutlined } from '@ant-design/icons';
import { stockApi } from './api';
import { useStockStore } from './store';
import { FilterPanel } from './components/FilterPanel';
import { StockList } from './components/StockList';
import { StockChart } from './components/StockChart';
import { FavoritesPanel } from './components/FavoritesPanel';
import { SettingsPanel } from './components/SettingsPanel';
import './App.css';

const { Header, Content } = Layout;
const { Title, Text } = Typography;

function App() {
  const {
    filteredStocks,
    setStocks,
    loading,
    setLoading,
    selectedStock,
    setSelectedStock,
    favorites,
    setSettingsVisible,
    getActiveStrategy,
  } = useStockStore();

  const [showFavorites, setShowFavorites] = useState(false);
  const activeStrategy = getActiveStrategy();

  // 加载股票池数据
  const loadStockPool = async () => {
    setLoading(true);
    try {
      const response = await stockApi.getStockPool();
      if (response.success) {
        setStocks(response.data);
      }
    } catch (error) {
      console.error('加载股票池失败:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStockPool();
  }, []);

  // 计算统计信息
  const upCount = filteredStocks.filter(s => s.changePercent > 0).length;
  const downCount = filteredStocks.filter(s => s.changePercent < 0).length;
  const avgChangePercent = filteredStocks.length > 0
    ? filteredStocks.reduce((sum, s) => sum + s.changePercent, 0) / filteredStocks.length
    : 0;

  return (
    <Layout style={{ minHeight: '100vh', background: '#f0f2f5' }}>
      <Header style={{
        background: '#fff',
        padding: '0 24px',
        boxShadow: '0 1px 4px rgba(0,21,41,0.08)',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center'
      }}>
        <Space>
          <Title level={4} style={{ margin: 0, color: '#1890ff' }}>
            股票选股工具
          </Title>
          <Text type="secondary">Stock Picker</Text>
          {activeStrategy && (
            <Tag color="blue">{activeStrategy.name}</Tag>
          )}
        </Space>
        <Space>
          <Button
            type="default"
            icon={<StarOutlined />}
            onClick={() => setShowFavorites(!showFavorites)}
          >
            自选股 ({favorites.length})
          </Button>
          <Button
            icon={<SettingOutlined />}
            onClick={() => setSettingsVisible(true)}
          >
            策略设置
          </Button>
          <Button
            type="primary"
            icon={<ReloadOutlined />}
            onClick={loadStockPool}
            loading={loading}
          >
            刷新数据
          </Button>
        </Space>
      </Header>

      <Content style={{ padding: '24px' }}>
        <Row gutter={[16, 16]}>
          <Col span={24}>
            <Card size="small">
              <Row gutter={16}>
                <Col span={6}>
                  <Statistic title="股票总数" value={filteredStocks.length} />
                </Col>
                <Col span={6}>
                  <Statistic
                    title="上涨"
                    value={upCount}
                    valueStyle={{ color: '#ff4d4f' }}
                    suffix={`/ ${filteredStocks.length}`}
                  />
                </Col>
                <Col span={6}>
                  <Statistic
                    title="下跌"
                    value={downCount}
                    valueStyle={{ color: '#52c41a' }}
                    suffix={`/ ${filteredStocks.length}`}
                  />
                </Col>
                <Col span={6}>
                  <Statistic
                    title="平均涨跌幅"
                    value={avgChangePercent}
                    precision={2}
                    suffix="%"
                    valueStyle={{ color: avgChangePercent >= 0 ? '#ff4d4f' : '#52c41a' }}
                  />
                </Col>
              </Row>
            </Card>
          </Col>

          <Col span={24}>
            <FilterPanel />
          </Col>

          <Col span={24}>
            <Card
              title={`股票池 (${filteredStocks.length} 只)`}
              size="small"
              extra={
                <Text type="secondary">
                  点击行查看详情 | 点击星标收藏
                </Text>
              }
            >
              <StockList
                onRowClick={(stock) => setSelectedStock(stock)}
              />
            </Card>
          </Col>
        </Row>
      </Content>

      <StockChart
        visible={!!selectedStock}
        stock={selectedStock}
        onClose={() => setSelectedStock(null)}
      />

      <FavoritesPanel
        visible={showFavorites}
        onClose={() => setShowFavorites(false)}
      />

      <SettingsPanel />
    </Layout>
  );
}

export default App;
