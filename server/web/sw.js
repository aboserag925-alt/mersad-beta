"use strict";
// No CacheStorage, token storage or offline actions. Only the decision-page
// navigation gets a static offline message. API requests are not intercepted.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", event => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || req.mode !== "navigate" ||
      url.origin !== self.location.origin || url.pathname !== "/decisions") return;
  event.respondWith(fetch(req, {cache: "no-store"}).catch(() => new Response(
    '<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>مرصاد</title><h1>مرصاد — غير متصل</h1><p>لا يمكن عرض أو تسجيل القرارات دون اتصال مؤكد. أعد فتح التطبيق بعد استعادة الاتصال.</p><p lang="en" dir="ltr">Offline — decisions are unavailable. Reopen the app after reconnecting.</p></html>',
    {status:503, headers:{"Content-Type":"text/html; charset=utf-8","Cache-Control":"no-store","Content-Security-Policy":"default-src 'none'; frame-ancestors 'none'; base-uri 'none'"}}
  )));
});
