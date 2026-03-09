import { useEffect, useState } from 'react';
import { Card, List, Tag, Button, Empty, Space, Divider } from 'antd';
import { StarFilled, DeleteOutlined, CloseOutlined } from '@ant-design/icons';
import type { Stock } from '../types';
import { useStockStore } from '../store';

interface FavoritesPanelProps {
  visible: boolean;
  onClose: () => void;
}

export const FavoritesPanel: React.FC<FavoritesPanelProps> = ({ visible, onClose }) => {
  const { stocks, favorites, toggleFavorite } = useStockStore();
  const [favoriteStocks, setFavoriteStocks] = useState<Stock[]>([]);

  useEffect(() => {
    const favStocks = stocks.filter(stock => favorites.includes(stock.code));
    setFavoriteStocks(favStocks);
  }, [stocks, favorites]);

  if (!visible) return null;

  return (
    <Card
      title={
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Space>
            <StarFilled style={{ color: '#faad14' }} />
            <span>自选股 ({favorites.length})</span>
          </Space>
          <Button type="text" icon={<CloseOutlined />} onClick={onClose} />
        </div>
      }
      size="small"
      style={{
        position: 'fixed',
        right: 16,
        top: 80,
        width: 300,
        maxHeight: 'calc(100vh - 100px)',
        zIndex: 1000,
        overflow: 'auto',
      }}
    >
      {favoriteStocks.length === 0 ? (
        <Empty description="暂无自选股" />
      ) : (
        <List
          dataSource={favoriteStocks}
          renderItem={(stock) => (
            <List.Item
              actions={[
                <Button
                  type="text"
                  size="small"
                  danger
                  icon={<DeleteOutlined />}
                  onClick={() => toggleFavorite(stock.code)}
                />
              ]}
            >
              <List.Item.Meta
                title={
                  <Space>
                    <span style={{ fontWeight: 'bold' }}>{stock.name}</span>
                    <span style={{ color: '#999', fontSize: 12 }}>{stock.code}</span>
                    <Tag color="blue" style={{ fontSize: 11 }}>{stock.industry}</Tag>
                  </Space>
                }
                description={
                  <Space split={<Divider type="vertical" />}>
                    <span style={{ color: stock.changePercent >= 0 ? '#ff4d4f' : '#52c41a', fontWeight: 'bold' }}>
                      {stock.price.toFixed(2)}
                    </span>
                    <span style={{ color: stock.changePercent >= 0 ? '#ff4d4f' : '#52c41a' }}>
                      {stock.changePercent > 0 ? '+' : ''}{stock.changePercent.toFixed(2)}%
                    </span>
                    <span>PE: {stock.pe.toFixed(1)}</span>
                  </Space>
                }
              />
            </List.Item>
          )}
        />
      )}
    </Card>
  );
};
