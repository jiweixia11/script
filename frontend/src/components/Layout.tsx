import { Outlet, Link, useLocation } from 'react-router-dom';
import { Film, FileText, Wand2, Home, Sparkles, Cpu } from 'lucide-react';
import { motion } from 'framer-motion';

const navItems = [
  { path: '/', label: '首页', icon: Home },
  { path: '/scripts', label: '剧本管理', icon: FileText },
  { path: '/generators', label: '提示词生成器', icon: Wand2 },
  { path: '/llm-config', label: 'LLM 配置', icon: Cpu },
];

export default function Layout() {
  const location = useLocation();

  return (
    <div className="min-h-screen bg-dark-900 grid-bg">
      {/* 背景装饰 */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden">
        <div className="absolute -top-40 -right-40 w-96 h-96 bg-accent-primary/10 rounded-full blur-3xl" />
        <div className="absolute -bottom-40 -left-40 w-96 h-96 bg-accent-secondary/10 rounded-full blur-3xl" />
      </div>

      {/* 侧边导航 */}
      <nav className="fixed left-0 top-0 h-full w-64 bg-dark-800/80 backdrop-blur-xl border-r border-dark-600 z-50">
        {/* Logo */}
        <Link to="/" className="flex items-center gap-3 p-6 border-b border-dark-600">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-accent-primary to-accent-rose flex items-center justify-center">
            <Film className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="font-display text-lg font-semibold text-white">剧本生成器</h1>
            <p className="text-xs text-gray-500">Script Generator</p>
          </div>
        </Link>

        {/* 导航菜单 */}
        <div className="p-4 space-y-2">
          {navItems.map((item) => {
            const isActive = location.pathname === item.path || 
              (item.path !== '/' && location.pathname.startsWith(item.path));
            const Icon = item.icon;

            return (
              <Link
                key={item.path}
                to={item.path}
                className={`
                  flex items-center gap-3 px-4 py-3 rounded-xl transition-all duration-200
                  ${isActive 
                    ? 'bg-accent-primary/10 text-accent-primary border border-accent-primary/20' 
                    : 'text-gray-400 hover:text-white hover:bg-dark-700'
                  }
                `}
              >
                <Icon className="w-5 h-5" />
                <span className="font-medium">{item.label}</span>
                {isActive && (
                  <motion.div
                    layoutId="nav-indicator"
                    className="ml-auto w-1.5 h-1.5 rounded-full bg-accent-primary"
                  />
                )}
              </Link>
            );
          })}
        </div>

        {/* 底部装饰 */}
        <div className="absolute bottom-0 left-0 right-0 p-4 border-t border-dark-600">
          <div className="flex items-center gap-2 text-xs text-gray-500">
            <Sparkles className="w-4 h-4 text-accent-primary" />
            <span>AI Powered</span>
          </div>
        </div>
      </nav>

      {/* 主内容区 */}
      <main className="ml-64 min-h-screen relative">
        <motion.div
          key={location.pathname}
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          className="p-8"
        >
          <Outlet />
        </motion.div>
      </main>
    </div>
  );
}

