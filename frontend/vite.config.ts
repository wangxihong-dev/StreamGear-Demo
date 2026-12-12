import { fileURLToPath, URL } from 'node:url'
import { realpathSync } from 'node:fs'
import { dirname } from 'node:path'
import type { Plugin, UserConfig } from 'vite'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import AutoImport from 'unplugin-auto-import/vite'
import Components from 'unplugin-vue-components/vite'
import { VantResolver } from '@vant/auto-import-resolver'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'

const pathResolve = (p: string): string =>
  fileURLToPath(new URL(p, import.meta.url))

/**
 * 开发模式专用：单 Vite dev server（base=/）同时承载 /h5/ 与 /admin/ 两套入口。
 * 生产构建不需要它——每个入口单独构建，自带 base（/h5/、/admin/），由 nginx 做 history fallback。
 *
 * 仅对“页面导航”生效：把 /h5 与 /admin 前缀的 HTML 路由分别回退到两个入口 html；
 * 源码与模块（/src、/@vite、/@fs 等）此前缀之外，原样放行。
 */
function devMultiAppPlugin(): Plugin {
  return {
    name: 'streamgear-dev-multi-app',
    apply: 'serve',
    configureServer(server) {
      server.middlewares.use((req, _res, next) => {
        if (!req.url) return next()
        const pathname = req.url.split('?')[0].split('#')[0]
        // /h5、/h5/、/h5/xxx 都回到 H5 入口；静态资源（如 /src/...）不会命中此前缀
        if (pathname === '/h5' || pathname.startsWith('/h5/')) {
          req.url = '/index.html'
          return next()
        }
        if (pathname === '/admin' || pathname.startsWith('/admin/')) {
          req.url = '/admin.html'
          return next()
        }
        next()
      })
    },
  }
}

/**
 * 把 admin.html 产物重命名为 index.html（输出到 dist/admin/index.html）。
 * rollup 默认沿用源文件 basename（admin.html），这里在产物写入前改名为 index.html。
 */
function renameAdminEntry(): Plugin {
  return {
    name: 'streamgear-rename-admin-entry',
    enforce: 'post',
    apply: 'build',
    generateBundle(_options, bundle) {
      // 用 enforce:'post' 保证在 Vite 内置 build-html 产出 html 之后执行；
      // 遍历查找 admin.html（bundle 的 key 与 fileName 均可能为 admin.html）。
      Object.keys(bundle).forEach((key) => {
        const chunk = bundle[key]
        if (
          chunk.type === 'asset' &&
          (key === 'admin.html' || chunk.fileName === 'admin.html')
        ) {
          chunk.fileName = 'index.html'
        }
      })
    },
  }
}

/** 按需引入：Vue/Router/Pinia API 自动导入；组件按需（Vant + Element Plus） */
function autoImportPlugins(): Plugin[] {
  return [
    AutoImport({
      imports: ['vue', 'vue-router', 'pinia'],
      dts: 'src/types/auto-imports.d.ts',
      resolvers: [ElementPlusResolver()],
    }),
    Components({
      dts: 'src/types/components.d.ts',
      resolvers: [VantResolver(), ElementPlusResolver()],
    }),
  ]
}

/**
 * worktree 的 node_modules 是指回主仓的 junction（目录联接），
 * 其真实路径在主仓 node_modules 下，需要显式加入 Vite 的 fs.allow，
 * 否则按需引入的 vant/element-plus 样式会被 “outside of serving allow list” 拦截。
 */
function fsAllow(): string[] {
  const root = pathResolve('./')
  const allow = [root]
  try {
    const realNodeModules = realpathSync(fileURLToPath(new URL('./node_modules', import.meta.url)))
    allow.push(realNodeModules)
    allow.push(dirname(realNodeModules))
  } catch {
    // 非 junction 环境（node_modules 为真实目录）时无需额外放行
  }
  return allow
}

/** 开发服务器通用配置：5173 端口 + /api、/uploads 代理到本地后端 */
function devServerConfig() {
  return {
    port: 5173,
    host: true,
    strictPort: false,
    fs: {
      allow: fsAllow(),
    },
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/uploads': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  }
}

const resolveAlias = {
  '@': pathResolve('./src'),
}

/**
 * H5（移动端，Vant）：base=/h5/，产物 dist/h5
 * 注意：开发命令（vite）以本配置为第一入口，dev 下 base 置 '/' 并挂载多应用中间件。
 */
const h5Config: UserConfig = {
  base: '/h5/',
  plugins: [vue(), devMultiAppPlugin(), ...autoImportPlugins()],
  resolve: { alias: resolveAlias },
  css: {
    preprocessorOptions: {
      scss: { api: 'modern-compiler' },
    },
  },
  build: {
    outDir: 'dist/h5',
    emptyOutDir: true,
    assetsDir: 'assets',
    rollupOptions: {
      input: {
        main: pathResolve('./index.html'),
      },
    },
  },
}

/**
 * PC 后台（Element Plus）：base=/admin/，产物 dist/admin
 */
const adminConfig: UserConfig = {
  base: '/admin/',
  plugins: [vue(), renameAdminEntry(), ...autoImportPlugins()],
  resolve: { alias: resolveAlias },
  css: {
    preprocessorOptions: {
      scss: { api: 'modern-compiler' },
    },
  },
  build: {
    outDir: 'dist/admin',
    emptyOutDir: true,
    assetsDir: 'assets',
    rollupOptions: {
      input: {
        admin: pathResolve('./admin.html'),
      },
    },
  },
}

/**
 * 开发模式（vite / vite dev）：单 dev server、base='/'，两个入口都能打开。
 * 生产构建（vite build）：分别构建 /h5、/admin 两套独立产物。
 */
export default defineConfig((env) => {
  if (env.command === 'serve') {
    return {
      base: '/',
      plugins: [vue(), devMultiAppPlugin(), ...autoImportPlugins()],
      resolve: { alias: resolveAlias },
      server: devServerConfig(),
      css: {
        preprocessorOptions: {
          scss: { api: 'modern-compiler' },
        },
      },
    }
  }
  // 构建：通过 --mode 指定构建哪个入口（见 package.json build 脚本）
  // mode=production（默认）构建 H5；mode=admin 构建 PC 后台。
  if (env.mode === 'admin') {
    return adminConfig
  }
  return h5Config
})
