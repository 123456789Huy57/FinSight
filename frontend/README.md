# FinSight frontend

Next.js 16 App Router, TypeScript, Tailwind CSS v4. Mọi dữ liệu đi qua `lib/api.ts` và proxy ở `app/api/v1/[...path]`.

```bash
npm install
npm run dev      # http://localhost:3000, cần backend ở cổng 8000 (đổi bằng BACKEND_API_URL)
npm test
npm run lint
npm run build
```

Màu và khoảng cách dùng token `--fs-*` trong `app/globals.css`. Bối cảnh dự án: xem [README ở thư mục gốc](../README.md).
