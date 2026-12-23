# OpenNote 前端

OpenNote 前端使用 Vue 3、TypeScript、Vite、Pinia 和 Vue Router。

## 本地开发

先在仓库根目录启动后端，再执行：

```bash
cd front/vue-flash
npm ci
npm run dev
```

默认开发地址为 `http://localhost:5173`，API 请求会代理到 `http://localhost:8000`。需要连接其他后端时，可设置 `VITE_PROXY_TARGET`。

## 质量检查

```bash
npm run type-check
npm run build
npm run lint
```

生产构建输出到 `dist/`。完整的 Docker 部署方式请查看仓库根目录的 README。
