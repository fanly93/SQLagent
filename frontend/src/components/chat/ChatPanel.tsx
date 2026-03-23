import { SendOutlined, DatabaseOutlined } from "@ant-design/icons";
import { Button, Input } from "antd";

const { TextArea } = Input;

export default function ChatPanel() {
  return (
    <div className="flex flex-col h-full">
      {/* 顶部数据源信息栏 */}
      <div className="flex items-center gap-2 px-4 py-2 bg-white border-b border-gray-200 text-sm text-gray-500">
        <DatabaseOutlined />
        <span>当前数据源: 演示电商库 | 库名: demo_ecommerce</span>
      </div>

      {/* 消息列表区域 */}
      <div className="flex-1 overflow-y-auto p-6">
        <div className="flex flex-col items-center justify-center h-full text-gray-400">
          <div className="text-4xl mb-4">💬</div>
          <div className="text-lg font-medium mb-2">智能问数系统</div>
          <div className="text-sm">输入自然语言问题，AI 帮你查询数据库并生成可视化图表</div>
        </div>
      </div>

      {/* 底部输入区域 */}
      <div className="p-4 bg-white border-t border-gray-200">
        <div className="flex gap-2 max-w-3xl mx-auto">
          <TextArea
            placeholder="输入你的数据查询问题，例如：各商品类目的销售额是多少？"
            autoSize={{ minRows: 1, maxRows: 4 }}
            className="flex-1"
          />
          <Button
            type="primary"
            icon={<SendOutlined />}
            className="self-end"
          >
            发送
          </Button>
        </div>
      </div>
    </div>
  );
}
