import {
  PlusOutlined,
  DatabaseOutlined,
  MessageOutlined,
} from "@ant-design/icons";
import { Button, Divider, Select } from "antd";

export default function Sidebar() {
  return (
    <div className="flex flex-col h-full p-4">
      {/* 数据源切换 */}
      <div className="mb-3">
        <div className="text-xs text-gray-400 mb-1 flex items-center gap-1">
          <DatabaseOutlined /> 数据源
        </div>
        <Select
          className="w-full"
          placeholder="选择数据源"
          options={[{ label: "演示电商库", value: "demo" }]}
          defaultValue="demo"
        />
        <Button type="link" size="small" className="!px-0 mt-1">
          管理数据源
        </Button>
      </div>

      <Divider className="!my-2" />

      {/* 新建对话 */}
      <Button type="primary" icon={<PlusOutlined />} block className="mb-3">
        新建对话
      </Button>

      {/* 会话列表 */}
      <div className="flex-1 overflow-y-auto">
        <div className="text-xs text-gray-400 mb-2">
          <MessageOutlined /> 历史对话
        </div>
        <div className="text-sm text-gray-400 text-center py-8">
          暂无对话记录
        </div>
      </div>

      {/* 底部模型信息 */}
      <div className="text-xs text-gray-400 text-center pt-2 border-t border-gray-100">
        当前模型: DeepSeek
      </div>
    </div>
  );
}
