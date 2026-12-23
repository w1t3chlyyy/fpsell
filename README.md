# Запуск: GitHub + Supabase + Vercel + cron-job.org

1. **Supabase.** Новый проект -> SQL Editor -> вставьте schema.sql -> Run.
   В настройках возьмите Project URL и секретный ключ (secret / service_role, не anon).
2. **GitHub.** Создайте ПРИВАТНЫЙ репозиторий и загрузите все файлы (папки сохранить).
   Ключи в репозиторий не кладите.
3. **Vercel.** Add New -> Project -> ваш репозиторий. Добавьте переменные из .env.example.
   CRON_SECRET придумайте сами: 32+ символа, только латиница и цифры. Deploy.
4. Напишите боту /start, затем один раз откройте в браузере
   https://ВАШ-ПРОЕКТ.vercel.app/setup?key=ВАШ_CRON_SECRET
5. Отправьте боту /models, впишите модель в AI_MODEL на Vercel и сделайте Redeploy.
6. **cron-job.org.** Два задания, каждое раз в минуту:
   - https://ВАШ-ПРОЕКТ.vercel.app/cron/funpay
   - https://ВАШ-ПРОЕКТ.vercel.app/cron/playerok

   В Advanced -> Headers добавьте: x-cron-secret = ваш CRON_SECRET.

Описание магазина для ИИ: shop.txt (после изменения сделайте commit).
Первый запуск cron только запоминает старые сообщения и заказы, без ответов.

Vercel Hobby разрешён только для некоммерческих проектов; для продаж нужен Pro.
FunPayAPI взят из sidor0912/FunPayCardinal (GPL-3.0).
