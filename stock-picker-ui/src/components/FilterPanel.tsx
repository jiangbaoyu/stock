import { Card, Form, Input, Select, InputNumber, Button, Space, Divider } from 'antd';
import { SearchOutlined, ClearOutlined } from '@ant-design/icons';
import { stockApi } from '../api';
import type { FilterOptions } from '../types';
import { useStockStore } from '../store';

const { Option } = Select;

export const FilterPanel: React.FC = () => {
  const [form] = Form.useForm();
  const { filters, setFilters } = useStockStore();
  const industries = stockApi.getIndustries();

  const handleSearch = (values: any) => {
    const newFilters: FilterOptions = {
      keyword: values.keyword || undefined,
      industry: values.industry || undefined,
      marketCapMin: values.marketCapMin || undefined,
      marketCapMax: values.marketCapMax || undefined,
      peMin: values.peMin || undefined,
      peMax: values.peMax || undefined,
      changePercentMin: values.changePercentMin || undefined,
      changePercentMax: values.changePercentMax || undefined,
    };
    setFilters(newFilters);
  };

  const handleReset = () => {
    form.resetFields();
    setFilters({});
  };

  const handleClear = () => {
    form.setFieldsValue({ keyword: '' });
    const newFilters = { ...filters };
    delete newFilters.keyword;
    setFilters(newFilters);
  };

  return (
    <Card title="筛选条件" size="small" style={{ marginBottom: 16 }}>
      <Form
        form={form}
        layout="inline"
        onFinish={handleSearch}
        initialValues={filters}
      >
        <Form.Item name="keyword" style={{ marginBottom: 8 }}>
          <Input
            placeholder="搜索代码/名称"
            prefix={<SearchOutlined />}
            allowClear
            style={{ width: 160 }}
            onChange={(e) => {
              if (!e.target.value) {
                handleClear();
              }
            }}
            onPressEnter={() => form.submit()}
          />
        </Form.Item>

        <Form.Item name="industry" style={{ marginBottom: 8 }}>
          <Select
            placeholder="选择行业"
            allowClear
            style={{ width: 120 }}
            onChange={() => form.submit()}
          >
            {industries.map(ind => (
              <Option key={ind} value={ind}>{ind}</Option>
            ))}
          </Select>
        </Form.Item>

        <Divider type="vertical" style={{ height: 24 }} />

        <Form.Item label="市值" style={{ marginBottom: 8 }}>
          <Space.Compact>
            <Form.Item name="marketCapMin" noStyle>
              <InputNumber
                placeholder="最小"
                min={0}
                style={{ width: 80 }}
                onChange={() => form.submit()}
              />
            </Form.Item>
            <span>-</span>
            <Form.Item name="marketCapMax" noStyle>
              <InputNumber
                placeholder="最大"
                min={0}
                style={{ width: 80 }}
                onChange={() => form.submit()}
              />
            </Form.Item>
          </Space.Compact>
        </Form.Item>

        <Form.Item label="市盈率" style={{ marginBottom: 8 }}>
          <Space.Compact>
            <Form.Item name="peMin" noStyle>
              <InputNumber
                placeholder="最小"
                min={0}
                style={{ width: 80 }}
                onChange={() => form.submit()}
              />
            </Form.Item>
            <span>-</span>
            <Form.Item name="peMax" noStyle>
              <InputNumber
                placeholder="最大"
                min={0}
                style={{ width: 80 }}
                onChange={() => form.submit()}
              />
            </Form.Item>
          </Space.Compact>
        </Form.Item>

        <Form.Item label="涨跌幅(%)" style={{ marginBottom: 8 }}>
          <Space.Compact>
            <Form.Item name="changePercentMin" noStyle>
              <InputNumber
                placeholder="最小"
                style={{ width: 80 }}
                onChange={() => form.submit()}
              />
            </Form.Item>
            <span>-</span>
            <Form.Item name="changePercentMax" noStyle>
              <InputNumber
                placeholder="最大"
                style={{ width: 80 }}
                onChange={() => form.submit()}
              />
            </Form.Item>
          </Space.Compact>
        </Form.Item>

        <Form.Item style={{ marginBottom: 8 }}>
          <Space>
            <Button type="primary" htmlType="submit" icon={<SearchOutlined />}>
              筛选
            </Button>
            <Button onClick={handleReset} icon={<ClearOutlined />}>
              重置
            </Button>
          </Space>
        </Form.Item>
      </Form>
    </Card>
  );
};
