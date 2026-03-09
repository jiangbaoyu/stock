import { Table, Tag, Button, Space, Tooltip } from 'antd';
import { StarOutlined, StarFilled, RiseOutlined, FallOutlined } from '@ant-design/icons';
import type { Stock } from '../types';
import { useStockStore } from '../store';

interface StockListProps {
  onRowClick?: (stock: Stock) => void;
}

export const StockList: React.FC<StockListProps> = ({ onRowClick }) => {
  const { filteredStocks, favorites, toggleFavorite } = useStockStore();

  const columns = [
    {
      title: '代码',
      dataIndex: 'code',
      key: 'code',
      width: 100,
      fixed: 'left' as const,
    },
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      width: 120,
    },
    {
      title: '行业',
      dataIndex: 'industry',
      key: 'industry',
      width: 100,
      render: (industry: string) => <Tag color="blue">{industry}</Tag>,
    },
    {
      title: '价格',
      dataIndex: 'price',
      key: 'price',
      width: 100,
      render: (price: number) => <span style={{ fontWeight: 'bold' }}>{price.toFixed(2)}</span>,
    },
    {
      title: '涨跌',
      dataIndex: 'change',
      key: 'change',
      width: 100,
      render: (change: number, record: Stock) => (
        <span style={{ color: record.changePercent >= 0 ? '#ff4d4f' : '#52c41a' }}>
          {change > 0 ? '+' : ''}{change.toFixed(2)}
        </span>
      ),
    },
    {
      title: '涨跌幅',
      dataIndex: 'changePercent',
      key: 'changePercent',
      width: 100,
      render: (percent: number) => (
        <Space>
          {percent >= 0 ? (
            <RiseOutlined style={{ color: '#ff4d4f' }} />
          ) : (
            <FallOutlined style={{ color: '#52c41a' }} />
          )}
          <span style={{ color: percent >= 0 ? '#ff4d4f' : '#52c41a' }}>
            {percent > 0 ? '+' : ''}{percent.toFixed(2)}%
          </span>
        </Space>
      ),
    },
    {
      title: '市盈率',
      dataIndex: 'pe',
      key: 'pe',
      width: 90,
      render: (pe: number) => <span>{pe.toFixed(1)}</span>,
    },
    {
      title: '市值',
      dataIndex: 'marketCap',
      key: 'marketCap',
      width: 100,
      render: (cap: number) => (
        <Tooltip title={`${cap} 亿元`}>
          <span>{cap > 10000 ? `${(cap / 10000).toFixed(1)}万` : cap}亿</span>
        </Tooltip>
      ),
    },
    {
      title: '成交额',
      dataIndex: 'volume',
      key: 'volume',
      width: 100,
      render: (vol: number) => (
        <Tooltip title={`${vol.toLocaleString()} 手`}>
          <span>{vol > 100000 ? `${(vol / 10000).toFixed(1)}万` : vol}</span>
        </Tooltip>
      ),
    },
    {
      title: '操作',
      key: 'action',
      width: 80,
      fixed: 'right' as const,
      render: (_: any, record: Stock) => (
        <Tooltip title={favorites.includes(record.code) ? '取消收藏' : '添加到收藏'}>
          <Button
            type="text"
            icon={favorites.includes(record.code) ? <StarFilled /> : <StarOutlined />}
            onClick={(e) => {
              e.stopPropagation();
              toggleFavorite(record.code);
            }}
            style={{ color: favorites.includes(record.code) ? '#faad14' : undefined }}
          />
        </Tooltip>
      ),
    },
  ];

  return (
    <Table
      columns={columns}
      dataSource={filteredStocks}
      rowKey="code"
      scroll={{ x: 900 }}
      onRow={(record) => ({
        onClick: () => onRowClick?.(record),
        style: { cursor: 'pointer' },
      })}
      size="small"
      pagination={{
        showSizeChanger: true,
        showQuickJumper: true,
        showTotal: (total) => `共 ${total} 只股票`,
        pageSizeOptions: ['10', '20', '50', '100'],
      }}
    />
  );
};
