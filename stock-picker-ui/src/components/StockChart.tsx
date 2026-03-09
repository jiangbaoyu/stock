import { useEffect, useState } from 'react';
import { Card, Drawer, Spin, Empty, Radio, Statistic, Row, Col } from 'antd';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ComposedChart, Bar, ReferenceLine } from 'recharts';
import type { Stock, ChartDataPoint } from '../types';
import { stockApi } from '../api';
import dayjs from 'dayjs';

interface StockChartProps {
  visible: boolean;
  stock: Stock | null;
  onClose: () => void;
}

export const StockChart: React.FC<StockChartProps> = ({ visible, stock, onClose }) => {
  const [chartData, setChartData] = useState<ChartDataPoint[]>([]);
  const [loading, setLoading] = useState(false);
  const [chartType, setChartType] = useState<'line' | 'candle'>('line');

  useEffect(() => {
    const fetchData = async () => {
      if (!stock) return;
      setLoading(true);
      try {
        const response = await stockApi.getStockChart(stock.code);
        if (response.success) {
          setChartData(response.data);
        }
      } catch (error) {
        console.error('获取图表数据失败:', error);
      } finally {
        setLoading(false);
      }
    };

    if (visible && stock) {
      fetchData();
    }
  }, [visible, stock]);

  if (!stock) return null;

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (active && payload && payload.length) {
      return (
        <div style={{
          background: '#fff',
          border: '1px solid #d9d9d9',
          borderRadius: '4px',
          padding: '8px',
          boxShadow: '0 2px 8px rgba(0,0,0,0.15)'
        }}>
          <p style={{ margin: 0, fontWeight: 'bold' }}>{dayjs(label).format('MM-DD')}</p>
          {chartType === 'line' ? (
            <p style={{ margin: '4px 0 0' }}>价格: {payload[0].value.toFixed(2)}</p>
          ) : (
            <>
              <p style={{ margin: '2px 0' }}>开: {payload[0].payload.open.toFixed(2)}</p>
              <p style={{ margin: '2px 0' }}>高: {payload[0].payload.high.toFixed(2)}</p>
              <p style={{ margin: '2px 0' }}>低: {payload[0].payload.low.toFixed(2)}</p>
              <p style={{ margin: '2px 0' }}>收: {payload[0].payload.close.toFixed(2)}</p>
            </>
          )}
        </div>
      );
    }
    return null;
  };

  return (
    <Drawer
      title={`${stock.name} (${stock.code})`}
      open={visible}
      onClose={onClose}
      width={800}
      styles={{ body: { padding: 16 } }}
    >
      <Card size="small" style={{ marginBottom: 16 }}>
        <Row gutter={16}>
          <Col span={6}>
            <Statistic
              title="最新价"
              value={stock.price}
              precision={2}
              valueStyle={{ color: stock.changePercent >= 0 ? '#ff4d4f' : '#52c41a' }}
            />
          </Col>
          <Col span={6}>
            <Statistic
              title="涨跌幅"
              value={stock.changePercent}
              precision={2}
              suffix="%"
              valueStyle={{ color: stock.changePercent >= 0 ? '#ff4d4f' : '#52c41a' }}
            />
          </Col>
          <Col span={6}>
            <Statistic title="市盈率" value={stock.pe} precision={1} />
          </Col>
          <Col span={6}>
            <Statistic title="市值" value={stock.marketCap} suffix="亿" />
          </Col>
        </Row>
      </Card>

      <Card
        size="small"
        title={
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span>价格走势</span>
            <Radio.Group
              value={chartType}
              onChange={(e) => setChartType(e.target.value)}
              size="small"
            >
              <Radio.Button value="line">折线图</Radio.Button>
              <Radio.Button value="candle">K线图</Radio.Button>
            </Radio.Group>
          </div>
        }
      >
        {loading ? (
          <div style={{ height: 400, display: 'flex', justifyContent: 'center', alignItems: 'center' }}>
            <Spin size="large" />
          </div>
        ) : chartData.length > 0 ? (
          <ResponsiveContainer width="100%" height={400}>
            {chartType === 'line' ? (
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis
                  dataKey="date"
                  tickFormatter={(value) => dayjs(value).format('MM-DD')}
                />
                <YAxis domain={['auto', 'auto']} />
                <Tooltip content={<CustomTooltip />} />
                <ReferenceLine
                  y={stock.price}
                  stroke="#ff4d4f"
                  strokeDasharray="2 2"
                  label={`当前价: ${stock.price}`}
                />
                <Line
                  type="monotone"
                  dataKey="close"
                  stroke="#1890ff"
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            ) : (
              <ComposedChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis
                  dataKey="date"
                  tickFormatter={(value) => dayjs(value).format('MM-DD')}
                />
                <YAxis domain={['auto', 'auto']} />
                <Tooltip content={<CustomTooltip />} />
                <ReferenceLine
                  y={stock.price}
                  stroke="#ff4d4f"
                  strokeDasharray="2 2"
                  label={`当前价: ${stock.price}`}
                />
                <Bar dataKey="volume" fill="#e6f7ff" opacity={0.3} yAxisId={0} />
                <Line
                  type="monotone"
                  dataKey="open"
                  stroke="#52c41a"
                  strokeWidth={1}
                  dot={false}
                  strokeDasharray="2 2"
                />
                <Line
                  type="monotone"
                  dataKey="close"
                  stroke="#1890ff"
                  strokeWidth={2}
                  dot={false}
                />
              </ComposedChart>
            )}
          </ResponsiveContainer>
        ) : (
          <Empty description="暂无图表数据" style={{ height: 400 }} />
        )}
      </Card>

      <Card size="small" title="成交量" style={{ marginTop: 16 }}>
        {chartData.length > 0 ? (
          <ResponsiveContainer width="100%" height={150}>
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis
                dataKey="date"
                tickFormatter={(value) => dayjs(value).format('MM-DD')}
              />
              <YAxis />
              <Tooltip />
              <Bar dataKey="volume" fill="#52c41a" />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <Empty description="暂无成交量数据" />
        )}
      </Card>
    </Drawer>
  );
};
