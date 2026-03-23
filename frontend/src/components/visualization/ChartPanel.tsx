import { BarChartOutlined } from "@ant-design/icons";
import { Tabs } from "antd";

export default function ChartPanel() {
  return (
    <div className="flex flex-col h-full p-4">
      <div className="text-sm font-medium mb-3 flex items-center gap-2">
        <BarChartOutlined />
        数据可视化
      </div>

      <Tabs
        items={[
          {
            key: "chart",
            label: "图表",
            children: (
              <div className="flex items-center justify-center h-64 text-gray-400 text-sm">
                <div className="text-center">
                  <div className="text-3xl mb-2">📊</div>
                  <div>查询数据后将在此展示图表</div>
                </div>
              </div>
            ),
          },
          {
            key: "table",
            label: "数据表",
            children: (
              <div className="flex items-center justify-center h-64 text-gray-400 text-sm">
                <div className="text-center">
                  <div className="text-3xl mb-2">📋</div>
                  <div>查询数据后将在此展示数据表格</div>
                </div>
              </div>
            ),
          },
        ]}
      />
    </div>
  );
}
