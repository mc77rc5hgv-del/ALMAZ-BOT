# ALMAZ Mini App

React, TypeScript, Vite. В браузере отображается гостевой каталог, в Telegram профиль и материалы загружаются через FastAPI.

```sh
npm ci
npm run dev
npm run build
npm run preview
```

Для публикации задай `VITE_API_BASE_URL` и `VITE_BOT_USERNAME` в окружении сборки. `VITE_SUPPORT_USERNAME` включает ссылку поддержки. Telegram открывает опубликованную сборку по адресу `MINIAPP_URL` из настроек бота.

Компоненты и экраны лежат в `src/components/` и `src/pages/`, стили в `src/styles/`.
