import Sidebar from "../components/sidebar/Sidebar";
import ChatPanel from "../components/chat/ChatPanel";
import ChartPanel from "../components/visualization/ChartPanel";

export default function MainLayout() {
  return (
    <div style={{ display: "flex", width: "100%", height: "100%", overflow: "hidden" }}>
      {/* 左侧 - 会话管理 + 数据源切换 */}
      <div
        style={{
          width: 280,
          flexShrink: 0,
          borderRight: "1px solid #e5e7eb",
          background: "#fff",
          overflowY: "auto",
        }}
      >
        <Sidebar />
      </div>

      {/* 中间 - 问答对话区 */}
      <div
        style={{
          flex: 1,
          display: "flex",
          flexDirection: "column",
          minWidth: 0,
          background: "#f9fafb",
        }}
      >
        <ChatPanel />
      </div>

      {/* 右侧 - 可视化图表面板 */}
      <div
        style={{
          width: 420,
          flexShrink: 0,
          borderLeft: "1px solid #e5e7eb",
          background: "#fff",
          overflowY: "auto",
        }}
      >
        <ChartPanel />
      </div>
    </div>
  );
}
