# Настройка: домен Namecheap + GitHub Pages + токен

Репозиторий: `dailysport1/dailysport.cc` · домен: `dailysport.cc`

---

## 1. DNS в Namecheap (5 минут)

1. Namecheap → **Domain List** → напротив `dailysport.cc` кнопка **Manage**.
2. Вкладка **Advanced DNS**.
3. **Удали** дефолтные записи, которые там уже есть: `CNAME  www → parkingpage.namecheap.com` и `URL Redirect  @`. Иначе они будут конфликтовать.
4. Добавь записи (**Add New Record**):

| Type | Host | Value | TTL |
|---|---|---|---|
| A Record | @ | 185.199.108.153 | Automatic |
| A Record | @ | 185.199.109.153 | Automatic |
| A Record | @ | 185.199.110.153 | Automatic |
| A Record | @ | 185.199.111.153 | Automatic |
| CNAME Record | www | dailysport1.github.io. | Automatic |

Важно: в CNAME указывается **аккаунт** (`dailysport1.github.io`), а не имя репозитория.

5. Сохрани (галочка / **Save All Changes**).

Проверить, что DNS разошёлся (через 5–30 минут):
```bash
dig +short dailysport.cc
dig +short www.dailysport.cc
```

## 2. Настройки GitHub Pages

1. Репозиторий → **Settings** → **Pages**.
2. **Source**: `Deploy from a branch` → Branch: `main`, folder `/ (root)` → **Save**.
3. **Custom domain**: введи `dailysport.cc` → **Save**.
   (Это автоматически создаст в репозитории файл `CNAME`. У нас он уже лежит в `site/CNAME`, так что можно просто задеплоить его — результат тот же.)
4. Подожди, пока появится «DNS check successful» и выдастся сертификат Let's Encrypt (обычно 10–60 мин).
5. Поставь галочку **Enforce HTTPS**.

Итог: `http://www.dailysport.cc` и `http://dailysport.cc` редиректят на `https://dailysport.cc`.

## 3. Токен для автопубликации

Нужен **fine-grained** PAT, ограниченный одним репозиторием.

1. Залогинься в аккаунт `dailysport1`.
2. https://github.com/settings/personal-access-tokens/new
   (или: аватар → Settings → Developer settings → Personal access tokens → Fine-grained tokens → **Generate new token**)
3. Заполни:
   - **Token name**: `dailysport-deploy`
   - **Expiration**: 90 дней (по истечении просто сгенерируешь новый)
   - **Resource owner**: `dailysport1`
   - **Repository access**: `Only select repositories` → выбрать `dailysport.cc`
   - **Permissions → Repository permissions**:
     - `Contents` → **Read and write** (обязательно, это заливка файлов)
     - `Pages` → **Read and write** (чтобы можно было управлять доменом/HTTPS через API)
     - `Metadata` → Read-only (включится само)
4. **Generate token** → скопируй значение `github_pat_...`. Оно показывается **один раз**.

Дальше:
```bash
cd ~/Desktop/1win/dailysport.cc
cp scripts/config.sh.example scripts/config.sh
# вставить токен в GITHUB_TOKEN=""
```
`scripts/config.sh` уже в `.gitignore`, и `deploy.sh` принудительно пропускает этот файл при загрузке.

## 4. Публикация

```bash
cd ~/Desktop/1win/dailysport.cc
bash scripts/deploy.sh site/
```

## Безопасность

- Токен только в `scripts/config.sh`, никогда не в файлах сайта и не в репозитории.
- Если токен всё же куда-то попал — сразу Revoke на странице токенов и создать новый.
