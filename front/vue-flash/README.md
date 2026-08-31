# vue-flash

This template should help get you started developing with Vue 3 in Vite.

## 云筏集前端架构

本工程是 RAG NoteBook 的 Vue 3 前端骨架，采用按业务域拆分的结构：

```text
src/
├── api/          # Axios 请求层、接口地址和领域 API
├── components/   # common、layout 及业务组件
├── composables/   # SSE、上传、分页、自动保存等可复用流程
├── config/        # 导航和运行时配置
├── layouts/       # MainLayout、AuthLayout
├── router/        # 路由和登录态守卫
├── stores/        # Pinia 全局状态
├── types/         # 通用及领域 TypeScript 类型
└── views/         # auth、dashboard、notes、chat、knowledge、graph、review、system
```

当前业务页先以占位视图提供可导航骨架，后续按 `docs/development_tasks.md` 的 VF-00～VF-08 任务逐步替换。旧的 `src/views/layout/` 和 `src/utils/request.ts` 暂时保留作为兼容代码，新功能统一使用 `src/layouts/`、`src/api/client.ts` 和 Pinia。

## Recommended IDE Setup

[VS Code](https://code.visualstudio.com/) + [Vue (Official)](https://marketplace.visualstudio.com/items?itemName=Vue.volar) (and disable Vetur).

## Recommended Browser Setup

- Chromium-based browsers (Chrome, Edge, Brave, etc.):
  - [Vue.js devtools](https://chromewebstore.google.com/detail/vuejs-devtools/nhdogjmejiglipccpnnnanhbledajbpd)
  - [Turn on Custom Object Formatter in Chrome DevTools](http://bit.ly/object-formatters)
- Firefox:
  - [Vue.js devtools](https://addons.mozilla.org/en-US/firefox/addon/vue-js-devtools/)
  - [Turn on Custom Object Formatter in Firefox DevTools](https://fxdx.dev/firefox-devtools-custom-object-formatters/)

## Type Support for `.vue` Imports in TS

TypeScript cannot handle type information for `.vue` imports by default, so we replace the `tsc` CLI with `vue-tsc` for type checking. In editors, we need [Volar](https://marketplace.visualstudio.com/items?itemName=Vue.volar) to make the TypeScript language service aware of `.vue` types.

## Customize configuration

See [Vite Configuration Reference](https://vite.dev/config/).

## Project Setup

```sh
npm install
```

### Compile and Hot-Reload for Development

```sh
npm run dev
```

### Type-Check, Compile and Minify for Production

```sh
npm run build
```

### Lint with [ESLint](https://eslint.org/)

```sh
npm run lint
```
