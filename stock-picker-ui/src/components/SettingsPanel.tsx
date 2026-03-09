import { useState, useEffect } from 'react';
import {
  Drawer,
  Tabs,
  Form,
  Input,
  Slider,
  Button,
  Card,
  Space,
  InputNumber,
  Divider,
  Tag,
  Alert,
  message,
  Popconfirm,
  Row,
  Col,
  Statistic,
  Switch,
  Modal,
} from 'antd';
import {
  SettingOutlined,
  PlusOutlined,
  DeleteOutlined,
  SaveOutlined,
  ThunderboltOutlined,
  BulbOutlined,
  KeyOutlined,
  ApiOutlined,
} from '@ant-design/icons';
import type { SelectionStrategy, FundamentalWeights } from '../types';
import { useStockStore } from '../store';
import { aiService } from '../aiService';

const { TabPane } = Tabs;
const { TextArea } = Input;

export const SettingsPanel: React.FC = () => {
  const [form] = Form.useForm();
  const [activeTab, setActiveTab] = useState('strategy');
  const [currentStrategy, setCurrentStrategy] = useState<SelectionStrategy | null>(null);
  const [aiAnalyzing, setAiAnalyzing] = useState(false);
  const [aiPrompt, setAiPrompt] = useState('');
  const [useRealAI, setUseRealAI] = useState(false);
  const [apiKeyModalVisible, setApiKeyModalVisible] = useState(false);
  const [apiKey, setApiKey] = useState('');

  const {
    strategies: storeStrategies,
    activeStrategyId,
    settingsVisible,
    setSettingsVisible,
    addStrategy,
    updateStrategy,
    deleteStrategy,
    setActiveStrategyId,
  } = useStockStore();

  // 初始化 AI 配置
  useEffect(() => {
    setApiKey(aiService.getApiKey() || '');
    setUseRealAI(aiService.isConfigured());
  }, []);

  useEffect(() => {
    const active = storeStrategies.find(s => s.name === activeStrategyId);
    if (active) {
      setCurrentStrategy(active);
      form.setFieldsValue(active);
    }
  }, [storeStrategies, activeStrategyId, form]);

  const handleStrategySelect = (strategyName: string) => {
    const strategy = storeStrategies.find(s => s.name === strategyName);
    if (strategy) {
      setCurrentStrategy(strategy);
      form.setFieldsValue(strategy);
      setActiveStrategyId(strategyName);
    }
  };

  const handleCreateStrategy = () => {
    const newStrategy: SelectionStrategy = {
      name: `新策略 ${storeStrategies.length + 1}`,
      description: '请编辑策略描述',
      fundamentalWeights: {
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
        industry: 5,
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
    addStrategy(newStrategy);
    setCurrentStrategy(newStrategy);
    form.setFieldsValue(newStrategy);
    message.success('新策略已创建');
  };

  const handleDeleteStrategy = (strategyName: string) => {
    deleteStrategy(strategyName);
    if (currentStrategy?.name === strategyName) {
      const remaining = storeStrategies.filter(s => s.name !== strategyName);
      if (remaining.length > 0) {
        setCurrentStrategy(remaining[0]);
        form.setFieldsValue(remaining[0]);
      } else {
        setCurrentStrategy(null);
      }
    }
    message.success('策略已删除');
  };

  const handleSaveStrategy = async () => {
    try {
      const values = await form.validateFields();
      if (currentStrategy) {
        updateStrategy(currentStrategy.name, values);
        message.success('策略已保存');
      }
    } catch (error) {
      message.error('保存失败，请检查输入');
    }
  };

  const handleAIGenerate = async () => {
    if (!aiPrompt.trim()) {
      message.warning('请输入选股思路描述');
      return;
    }

    if (useRealAI && !aiService.isConfigured()) {
      message.warning('请先配置 Claude API Key');
      setApiKeyModalVisible(true);
      return;
    }

    setAiAnalyzing(true);
    try {
      let generatedStrategy: SelectionStrategy;

      if (useRealAI) {
        // 使用真实 AI API
        const response = await aiService.analyzePrompt(aiPrompt);
        if (!response.success || !response.strategy) {
          message.error(response.error || 'AI分析失败');
          return;
        }
        generatedStrategy = response.strategy;
      } else {
        // 使用模拟 AI 逻辑
        message.info('使用模拟 AI 分析（未配置真实 API）');
        await new Promise(resolve => setTimeout(resolve, 1500));
        generatedStrategy = aiService.generateMockStrategy(aiPrompt);
      }

      // 先添加到 store
      addStrategy(generatedStrategy);

      // 等待 store 更新
      await new Promise(resolve => setTimeout(resolve, 50));

      // 更新组件状态
      setCurrentStrategy(generatedStrategy);
      setActiveStrategyId(generatedStrategy.name);
      form.setFieldsValue(generatedStrategy);
      setAiPrompt('');
      message.success('AI策略生成成功！');
    } catch (error) {
      console.error('AI生成失败:', error);
      message.error('AI分析失败');
    } finally {
      setAiAnalyzing(false);
    }
  };

  const handleSaveApiKey = () => {
    if (!apiKey.trim()) {
      message.warning('请输入 API Key');
      return;
    }
    aiService.setApiKey(apiKey);
    setUseRealAI(true);
    setApiKeyModalVisible(false);
    message.success('API Key 已保存');
  };

  const handleClearApiKey = () => {
    localStorage.removeItem('claude_api_key');
    setApiKey('');
    setUseRealAI(false);
    message.info('API Key 已清除');
  };

  const calculateTotalWeight = (weights: FundamentalWeights): number => {
    return Object.values(weights).reduce((sum: number, val: number) => sum + val, 0);
  };

  const totalWeight: number = currentStrategy ? calculateTotalWeight(currentStrategy.fundamentalWeights) : 100;
  const totalStocks = currentStrategy
    ? Object.values(currentStrategy.poolComposition).reduce((sum, val) => sum + val, 0)
    : 10;

  return (
    <Drawer
      title={
        <Space>
          <SettingOutlined />
          <span>选股策略设置</span>
        </Space>
      }
      open={settingsVisible}
      onClose={() => setSettingsVisible(false)}
      width={900}
      styles={{ body: { padding: '16px' } }}
    >
      <Tabs activeKey={activeTab} onChange={setActiveTab}>
        {/* 策略管理 */}
        <TabPane tab="策略管理" key="strategy">
          <Space direction="vertical" style={{ width: '100%' }} size="middle">
            <Card size="small" title="策略列表">
              <Space wrap>
                {storeStrategies.map((strategy) => (
                  <Tag
                    key={strategy.name}
                    color={strategy.name === activeStrategyId ? 'blue' : 'default'}
                    style={{ cursor: 'pointer', padding: '4px 12px', fontSize: 14 }}
                    onClick={() => handleStrategySelect(strategy.name)}
                  >
                    {strategy.name}
                    {strategy.aiGenerated && <ThunderboltOutlined style={{ marginLeft: 4 }} />}
                  </Tag>
                ))}
                <Button
                  type="dashed"
                  icon={<PlusOutlined />}
                  onClick={handleCreateStrategy}
                  size="small"
                >
                  新建策略
                </Button>
              </Space>
              {currentStrategy && (
                <Popconfirm
                  title="确定删除此策略？"
                  onConfirm={() => handleDeleteStrategy(currentStrategy.name)}
                  disabled={storeStrategies.length === 1}
                >
                  <Button
                    danger
                    size="small"
                    icon={<DeleteOutlined />}
                    disabled={storeStrategies.length === 1}
                  >
                    删除当前策略
                  </Button>
                </Popconfirm>
              )}
            </Card>

            {currentStrategy && (
              <Card size="small" title="策略信息">
                <Form form={form} layout="vertical">
                  <Form.Item name="name" label="策略名称" rules={[{ required: true }]}>
                    <Input />
                  </Form.Item>
                  <Form.Item name="description" label="策略描述">
                    <TextArea rows={3} />
                  </Form.Item>
                </Form>
              </Card>
            )}
          </Space>
        </TabPane>

        {/* 基本面打分权重 */}
        <TabPane tab="基本面权重" key="fundamental">
          <Alert
            message={`当前总权重: ${totalWeight}${totalWeight !== 100 ? ` (建议100，当前差${100 - totalWeight})` : ' ✓'}`}
            type={totalWeight === 100 ? 'success' : 'warning'}
            style={{ marginBottom: 16 }}
          />

          <Form form={form} layout="vertical">
            <Card size="small" title="成长性指标">
              <Row gutter={16}>
                <Col span={12}>
                  <Form.Item name={['fundamentalWeights', 'revenueGrowth']} label="营收增长率">
                    <Slider min={0} max={30} marks={{ 0: '0', 15: '15', 30: '30' }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name={['fundamentalWeights', 'profitGrowth']} label="利润增长率">
                    <Slider min={0} max={30} marks={{ 0: '0', 15: '15', 30: '30' }} />
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            <Card size="small" title="盈利能力">
              <Row gutter={16}>
                <Col span={8}>
                  <Form.Item name={['fundamentalWeights', 'roe']} label="ROE">
                    <Slider min={0} max={30} marks={{ 0: '0', 15: '15', 30: '30' }} />
                  </Form.Item>
                </Col>
                <Col span={8}>
                  <Form.Item name={['fundamentalWeights', 'roa']} label="ROA">
                    <Slider min={0} max={20} marks={{ 0: '0', 10: '10', 20: '20' }} />
                  </Form.Item>
                </Col>
                <Col span={8}>
                  <Form.Item name={['fundamentalWeights', 'grossMargin']} label="毛利率">
                    <Slider min={0} max={15} marks={{ 0: '0', 8: '8', 15: '15' }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name={['fundamentalWeights', 'netMargin']} label="净利率">
                    <Slider min={0} max={15} marks={{ 0: '0', 8: '8', 15: '15' }} />
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            <Card size="small" title="估值指标">
              <Row gutter={16}>
                <Col span={8}>
                  <Form.Item name={['fundamentalWeights', 'pe']} label="PE">
                    <Slider min={0} max={25} marks={{ 0: '0', 12: '12', 25: '25' }} />
                  </Form.Item>
                </Col>
                <Col span={8}>
                  <Form.Item name={['fundamentalWeights', 'pb']} label="PB">
                    <Slider min={0} max={20} marks={{ 0: '0', 10: '10', 20: '20' }} />
                  </Form.Item>
                </Col>
                <Col span={8}>
                  <Form.Item name={['fundamentalWeights', 'ps']} label="PS">
                    <Slider min={0} max={15} marks={{ 0: '0', 8: '8', 15: '15' }} />
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            <Card size="small" title="财务健康">
              <Row gutter={16}>
                <Col span={12}>
                  <Form.Item name={['fundamentalWeights', 'debtRatio']} label="负债率">
                    <Slider min={0} max={15} marks={{ 0: '0', 8: '8', 15: '15' }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name={['fundamentalWeights', 'currentRatio']} label="流动比率">
                    <Slider min={0} max={15} marks={{ 0: '0', 8: '8', 15: '15' }} />
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            <Card size="small" title="附加分">
              <Row gutter={16}>
                <Col span={12}>
                  <Form.Item name={['fundamentalWeights', 'industry']} label="行业景气度">
                    <Slider min={0} max={20} marks={{ 0: '0', 10: '10', 20: '20' }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name={['fundamentalWeights', 'moat']} label="护城河">
                    <Slider min={0} max={20} marks={{ 0: '0', 10: '10', 20: '20' }} />
                  </Form.Item>
                </Col>
              </Row>
            </Card>
          </Form>
        </TabPane>

        {/* 选股池构成 */}
        <TabPane tab="选股池构成" key="composition">
          <Alert
            message={`当前总计: ${totalStocks} 只股票`}
            type="info"
            style={{ marginBottom: 16 }}
          />

          <Form form={form} layout="vertical">
            <Card size="small" title="股票类型配置">
              <Row gutter={[16, 16]}>
                <Col span={12}>
                  <Card size="small" type="inner">
                    <Statistic title="核心股（白马/龙头）" value={form.getFieldValue(['poolComposition', 'coreStocks']) || 0} suffix="只" />
                    <Form.Item name={['poolComposition', 'coreStocks']} style={{ marginTop: 8 }}>
                      <InputNumber min={0} max={10} style={{ width: '100%' }} />
                    </Form.Item>
                  </Card>
                </Col>
                <Col span={12}>
                  <Card size="small" type="inner">
                    <Statistic title="成长股" value={form.getFieldValue(['poolComposition', 'growthStocks']) || 0} suffix="只" />
                    <Form.Item name={['poolComposition', 'growthStocks']} style={{ marginTop: 8 }}>
                      <InputNumber min={0} max={10} style={{ width: '100%' }} />
                    </Form.Item>
                  </Card>
                </Col>
                <Col span={12}>
                  <Card size="small" type="inner">
                    <Statistic title="价值股" value={form.getFieldValue(['poolComposition', 'valueStocks']) || 0} suffix="只" />
                    <Form.Item name={['poolComposition', 'valueStocks']} style={{ marginTop: 8 }}>
                      <InputNumber min={0} max={10} style={{ width: '100%' }} />
                    </Form.Item>
                  </Card>
                </Col>
                <Col span={12}>
                  <Card size="small" type="inner">
                    <Statistic title="周期股" value={form.getFieldValue(['poolComposition', 'cyclicalStocks']) || 0} suffix="只" />
                    <Form.Item name={['poolComposition', 'cyclicalStocks']} style={{ marginTop: 8 }}>
                      <InputNumber min={0} max={10} style={{ width: '100%' }} />
                    </Form.Item>
                  </Card>
                </Col>
                <Col span={12}>
                  <Card size="small" type="inner">
                    <Statistic title="困境反转股" value={form.getFieldValue(['poolComposition', 'turnStocks']) || 0} suffix="只" />
                    <Form.Item name={['poolComposition', 'turnStocks']} style={{ marginTop: 8 }}>
                      <InputNumber min={0} max={10} style={{ width: '100%' }} />
                    </Form.Item>
                  </Card>
                </Col>
              </Row>
            </Card>
          </Form>
        </TabPane>

        {/* 技术参数 */}
        <TabPane tab="技术参数" key="technical">
          <Form form={form} layout="vertical">
            <Card size="small" title="趋势指标">
              <Row gutter={16}>
                <Col span={12}>
                  <Form.Item name={['technicalParams', 'maShort']} label="短期均线（日）">
                    <InputNumber min={1} max={60} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name={['technicalParams', 'maLong']} label="长期均线（日）">
                    <InputNumber min={1} max={250} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            <Card size="small" title="量能指标">
              <Row gutter={16}>
                <Col span={12}>
                  <Form.Item name={['technicalParams', 'volumeMaDays']} label="均量线天数">
                    <InputNumber min={1} max={60} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name={['technicalParams', 'volumeRatioMin']} label="最小量比">
                    <InputNumber min={0.5} max={5} step={0.1} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            <Card size="small" title="动量指标（RSI）">
              <Row gutter={16}>
                <Col span={8}>
                  <Form.Item name={['technicalParams', 'rsiPeriod']} label="RSI周期">
                    <InputNumber min={1} max={30} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
                <Col span={8}>
                  <Form.Item name={['technicalParams', 'rsiOversold']} label="超卖线">
                    <InputNumber min={10} max={40} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
                <Col span={8}>
                  <Form.Item name={['technicalParams', 'rsiOverbought']} label="超买线">
                    <InputNumber min={60} max={90} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            <Card size="small" title="形态识别">
              <Row gutter={16}>
                <Col span={12}>
                  <Form.Item name={['technicalParams', 'supportPrice']} label="支撑价（相对当前）">
                    <InputNumber min={-0.5} max={0} step={0.01} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item name={['technicalParams', 'resistancePrice']} label="压力价（相对当前）">
                    <InputNumber min={0} max={0.5} step={0.01} style={{ width: '100%' }} />
                  </Form.Item>
                </Col>
              </Row>
            </Card>
          </Form>
        </TabPane>

        {/* AI 生成 */}
        <TabPane tab={<span><ThunderboltOutlined /> AI生成</span>} key="ai">
          <Alert
            message="AI智能分析"
            description="用自然语言描述您的选股思路，AI将自动为您生成完整的选股策略配置。"
            type="info"
            showIcon
            action={
              <Space>
                <span>使用真实AI:</span>
                <Switch
                  checked={useRealAI}
                  onChange={setUseRealAI}
                  checkedChildren="是"
                  unCheckedChildren="否"
                />
                <Button
                  type="text"
                  icon={<KeyOutlined />}
                  onClick={() => setApiKeyModalVisible(true)}
                >
                  {useRealAI ? '配置API' : '配置'}
                </Button>
              </Space>
            }
            style={{ marginBottom: 16 }}
          />

          <Card size="small" title="选股思路描述">
            <Form layout="vertical">
              <Form.Item label="描述您的选股思路">
                <TextArea
                  rows={6}
                  placeholder="例如：我偏好高ROE、低估值的价值型股票，同时关注行业景气度，技术面要求股价在20日均线之上，成交量放大..."
                  value={aiPrompt}
                  onChange={(e) => setAiPrompt(e.target.value)}
                />
              </Form.Item>
              <Form.Item>
                <Button
                  type="primary"
                  icon={<BulbOutlined />}
                  onClick={handleAIGenerate}
                  loading={aiAnalyzing}
                  block
                >
                  {aiAnalyzing ? 'AI分析中...' : useRealAI ? 'AI生成策略（真实）' : 'AI生成策略（模拟）'}
                </Button>
              </Form.Item>
            </Form>
          </Card>

          <Card size="small" title="示例提示词" style={{ marginTop: 16 }}>
            <Space direction="vertical" style={{ width: '100%' }}>
              <Alert
                message="价值投资风格"
                description="寻找低PE、高ROE的白马股，注重财务健康，不追涨杀跌，长期持有"
                onClick={() => setAiPrompt('寻找低PE、高ROE的白马股，注重财务健康，不追涨杀跌，长期持有')}
                style={{ cursor: 'pointer' }}
              />
              <Alert
                message="成长投资风格"
                description="关注营收和利润高速增长的成长股，可以接受较高估值，注重行业景气度和技术面突破"
                onClick={() => setAiPrompt('关注营收和利润高速增长的成长股，可以接受较高估值，注重行业景气度和技术面突破')}
                style={{ cursor: 'pointer' }}
              />
              <Alert
                message="技术分析风格"
                description="以技术分析为主，关注均线多头排列、成交量放大、RSI超卖反弹等技术信号"
                onClick={() => setAiPrompt('以技术分析为主，关注均线多头排列、成交量放大、RSI超卖反弹等技术信号')}
                style={{ cursor: 'pointer' }}
              />
            </Space>
          </Card>
        </TabPane>
      </Tabs>

      <Divider />

      <Space style={{ position: 'absolute', bottom: 16, right: 16 }}>
        <Button onClick={() => setSettingsVisible(false)}>取消</Button>
        <Button type="primary" icon={<SaveOutlined />} onClick={handleSaveStrategy}>
          保存策略
        </Button>
      </Space>

      {/* API Key 配置弹窗 */}
      <Modal
        title={
          <Space>
            <ApiOutlined />
            <span>Claude API Key 配置</span>
          </Space>
        }
        open={apiKeyModalVisible}
        onCancel={() => setApiKeyModalVisible(false)}
        footer={[
          <Button key="clear" danger onClick={handleClearApiKey}>
            清除
          </Button>,
          <Button key="save" type="primary" onClick={handleSaveApiKey}>
            保存
          </Button>,
        ]}
      >
        <Alert
          message="API Key 将保存在浏览器本地存储中"
          description="您的 API Key 仅保存在本地浏览器，不会发送到任何第三方服务器。"
          type="warning"
          showIcon
          style={{ marginBottom: 16 }}
        />
        <Form layout="vertical">
          <Form.Item label="Claude API Key">
            <Input.Password
              placeholder="sk-ant-xxxxxxxxx"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              prefix={<KeyOutlined />}
            />
          </Form.Item>
          <div style={{ fontSize: 12, color: '#999' }}>
            获取 API Key: <a href="https://console.anthropic.com/" target="_blank" rel="noopener noreferrer">https://console.anthropic.com/</a>
          </div>
        </Form>
      </Modal>
    </Drawer>
  );
};
