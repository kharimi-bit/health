-- ============================================================
-- Дневник здоровья — схема Supabase (продуктовая с первого дня)
-- ============================================================
-- Ключевая идея плана B: user_id на каждой записи + RLS включён,
-- даже пока пользователь один (Александр). Переход «личное → мультиюзер»
-- позже = подключить Supabase Auth, а не переписывать бота.
--
-- Как применить: Supabase → SQL Editor → вставить весь файл → Run.
-- ============================================================

-- 1. Профили пользователей ------------------------------------
-- id ссылается на auth.users (когда появится веб-вход через Supabase Auth).
-- Пока веб-аккаунтов нет — бот создаёт «теневой» профиль по telegram_id.
create table if not exists public.profiles (
  id           uuid primary key default gen_random_uuid(),
  auth_user_id uuid unique references auth.users(id) on delete cascade, -- null пока нет веб-входа
  telegram_id  bigint unique,          -- по нему бот находит пользователя
  name         text,
  created_at   timestamptz not null default now()
);

-- 2. Тренировки -----------------------------------------------
create table if not exists public.workouts (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references public.profiles(id) on delete cascade,
  date       date not null default current_date,
  type       text not null default 'strength'
             check (type in ('strength','football','padel','other')),
  title      text,          -- краткое: «Ноги тяжёлые»
  details    text,          -- полный текст записи
  created_at timestamptz not null default now()
);

-- 3. Питание --------------------------------------------------
create table if not exists public.meals (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references public.profiles(id) on delete cascade,
  date       date not null default current_date,
  meal_type  text not null default 'snack'
             check (meal_type in ('breakfast','lunch','dinner','snack')),
  description text not null,
  created_at timestamptz not null default now()
);

-- 4. Сон ------------------------------------------------------
create table if not exists public.sleep (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references public.profiles(id) on delete cascade,
  date        date not null default current_date,
  night_hours numeric(4,1),
  day_hours   numeric(4,1) default 0,
  quality     int check (quality between 1 and 10),
  created_at  timestamptz not null default now()
);

-- 5. Фото прогресса -------------------------------------------
-- Сам файл лежит в Storage-бакете 'progress-photos', тут — путь и мета.
create table if not exists public.photos (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null references public.profiles(id) on delete cascade,
  date         date not null default current_date,
  category     text not null default 'body' check (category in ('face','body')),
  storage_path text not null,   -- напр. '<user_id>/2026-07-15_1200.jpg'
  created_at   timestamptz not null default now()
);

-- Индексы под типовые выборки (лента по дате, статистика) -------
create index if not exists idx_workouts_user_date on public.workouts(user_id, date desc);
create index if not exists idx_meals_user_date    on public.meals(user_id, date desc);
create index if not exists idx_sleep_user_date    on public.sleep(user_id, date desc);
create index if not exists idx_photos_user_date   on public.photos(user_id, date desc);

-- ============================================================
-- RLS: включаем везде. Бот пишет service_role-ключом (обходит RLS),
-- а будущий сайт/приложение — только свои строки (auth.uid()).
-- ============================================================
alter table public.profiles enable row level security;
alter table public.workouts enable row level security;
alter table public.meals    enable row level security;
alter table public.sleep    enable row level security;
alter table public.photos   enable row level security;

-- Профиль: пользователь видит/меняет только свой (по auth_user_id).
drop policy if exists "own profile" on public.profiles;
create policy "own profile" on public.profiles
  for all using (auth_user_id = auth.uid()) with check (auth_user_id = auth.uid());

-- Данные: доступ, если строка принадлежит профилю текущего auth-юзера.
-- Хелпер: связка profiles.auth_user_id = auth.uid().
drop policy if exists "own workouts" on public.workouts;
create policy "own workouts" on public.workouts for all
  using  (user_id in (select id from public.profiles where auth_user_id = auth.uid()))
  with check (user_id in (select id from public.profiles where auth_user_id = auth.uid()));

drop policy if exists "own meals" on public.meals;
create policy "own meals" on public.meals for all
  using  (user_id in (select id from public.profiles where auth_user_id = auth.uid()))
  with check (user_id in (select id from public.profiles where auth_user_id = auth.uid()));

drop policy if exists "own sleep" on public.sleep;
create policy "own sleep" on public.sleep for all
  using  (user_id in (select id from public.profiles where auth_user_id = auth.uid()))
  with check (user_id in (select id from public.profiles where auth_user_id = auth.uid()));

drop policy if exists "own photos" on public.photos;
create policy "own photos" on public.photos for all
  using  (user_id in (select id from public.profiles where auth_user_id = auth.uid()))
  with check (user_id in (select id from public.profiles where auth_user_id = auth.uid()));

-- ============================================================
-- Связь тренер ↔ клиент (задел под B2B, план B).
-- Пока в UX бота не используется — но БД готова: когда добавишь
-- дашборд тренера, структура и доступы уже на месте.
-- Один человек может быть и клиентом, и тренером — потому связь
-- вынесена в отдельную таблицу, а не в поле profiles.
-- ============================================================
create table if not exists public.coach_links (
  id         uuid primary key default gen_random_uuid(),
  coach_id   uuid not null references public.profiles(id) on delete cascade,
  client_id  uuid not null references public.profiles(id) on delete cascade,
  status     text not null default 'pending' check (status in ('pending','active','revoked')),
  created_at timestamptz not null default now(),
  unique (coach_id, client_id),
  check (coach_id <> client_id)
);
create index if not exists idx_coach_links_coach  on public.coach_links(coach_id);
create index if not exists idx_coach_links_client on public.coach_links(client_id);

alter table public.coach_links enable row level security;

-- Тренер управляет своими связями; клиент видит связи к себе (чтобы одобрить).
drop policy if exists "coach manages links" on public.coach_links;
create policy "coach manages links" on public.coach_links for all
  using  (coach_id  in (select id from public.profiles where auth_user_id = auth.uid()))
  with check (coach_id in (select id from public.profiles where auth_user_id = auth.uid()));

drop policy if exists "client sees own links" on public.coach_links;
create policy "client sees own links" on public.coach_links for select
  using (client_id in (select id from public.profiles where auth_user_id = auth.uid()));

-- Тренер читает данные клиента ТОЛЬКО при активной (одобренной клиентом) связи.
-- Согласие = status='active'. Фото лица/тела — часть прогресса, но требуют согласия.
create or replace function public.is_active_client(target uuid) returns boolean
language sql stable security invoker as $$
  select exists (
    select 1 from public.coach_links cl
    join public.profiles p on p.id = cl.coach_id
    where p.auth_user_id = auth.uid()
      and cl.client_id = target
      and cl.status = 'active'
  );
$$;

drop policy if exists "coach reads client workouts" on public.workouts;
create policy "coach reads client workouts" on public.workouts
  for select using (public.is_active_client(user_id));

drop policy if exists "coach reads client meals" on public.meals;
create policy "coach reads client meals" on public.meals
  for select using (public.is_active_client(user_id));

drop policy if exists "coach reads client sleep" on public.sleep;
create policy "coach reads client sleep" on public.sleep
  for select using (public.is_active_client(user_id));

drop policy if exists "coach reads client photos" on public.photos;
create policy "coach reads client photos" on public.photos
  for select using (public.is_active_client(user_id));

-- ============================================================
-- Storage-бакет для фото прогресса.
-- Приватный: фото лица/тела не должны быть публичными.
-- Бот пишет service_role-ключом. Для сайта позже добавишь storage-политику
-- по префиксу пути = <user_id>/.
-- ============================================================
insert into storage.buckets (id, name, public)
values ('progress-photos', 'progress-photos', false)
on conflict (id) do nothing;
