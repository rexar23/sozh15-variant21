# Жылжымайтын мүлікті жалға беруді басқару жүйесі

Satpaev University, «DevOps қолданбалы аспектілері», СӨЖ № 15, 21-нұсқа.

Қосымша мүлік иелерін, жалға берілетін нысандарды және өтінімдерді тіркейді. Нысандарды айлық бағасы мен ауданының төменгі және жоғарғы шектері бойынша іздеуге болады.

## Windows жүйесінде Docker Desktop арқылы іске қосу

Docker Desktop бағдарламасын Linux containers режимінде іске қосыңыз. Жоба каталогында Git Bash ашыңыз.

```bash
bash deploy.sh
```

Браузерде [http://127.0.0.1:8080](http://127.0.0.1:8080) мекенжайын ашыңыз. Порт бос болмаса, `.env` файлындағы `APP_PORT` мәнін ауыстырып, сценарийді қайта іске қосыңыз. Compose сыртқа тек NGINX проксиін шығарады. SQLite файлы `rental_data` томында сақталады.

Docker қолжетімсіз кезде Python 3.12 арқылы бағдарламалық бөлікті тексеруге болады. `python app.py` пәрменін орындап, [http://127.0.0.1:8000](http://127.0.0.1:8000) мекенжайына өтіңіз. Бұл режимде деректер жергілікті `rental.sqlite` файлына жазылады.

## API

| Әдіс | Мекенжай | Мақсаты |
| --- | --- | --- |
| GET | /health | ДҚ кестелерінің қолжетімділігі |
| GET, POST | /api/owners | Иелер тізімі және жаңа ие |
| GET, POST | /api/properties | Нысандар тізімі және жаңа нысан |
| GET, POST | /api/requests | Өтінімдер тізімі және жаңа өтінім |

POST үшін JSON өрістері иеде `name`, нысанда `title`, `owner_id`, `price`, `area`, өтінімде `applicant`, `property_id`. Нысандарды сүзу үшін `min_price`, `max_price`, `min_area`, `max_area` параметрлеріне оң бүтін сан беріңіз. Шектер нәтижеге кіреді. Жүйе шынайы клиенттік дерекпен жұмыс істеуге арналмаған оқу прототипі. Көрсетілімде ойдан шығарылған есімдерді пайдаланыңыз.

## Тексеру және бақылау

```bash
python -m unittest discover -s tests -v
bash status.sh
docker compose stats --no-stream
docker compose logs --no-color --tail=40 app proxy
docker compose logs --no-color app proxy | awk '/GET \/health/ || /ERROR/'
docker compose exec -T app id
docker compose exec -T proxy id
docker compose port proxy 8080
git check-ignore .env
```

Апатты тексеру үшін `docker compose stop app` пәрменін орындаңыз. Содан кейін `bash status.sh` проксиден қате қайтарады. `docker compose logs --tail=20 proxy` арқылы оқиғаны қараңыз. `docker compose up -d --wait` және `bash status.sh` арқылы жүйені қайта тексеріңіз.

## Бэкап және қалпына келтіру

```bash
dump=$(bash backup.sh)
printf '%s\n' "$dump"
bash restore.sh "$dump"
bash status.sh
```

`backup.sh` сценарийін жұмыс күндері немесе күн сайын бір уақытта жоспарлауға болады. Қорғау алдында ие, нысан және өтінім қосыңыз. Дамп алыңыз, жаңа өтінім енгізіңіз, одан кейін дампты қалпына келтіріңіз. Дамптан кейінгі өтінім нәтижеден жоғалып, бастапқы өтінім қалуы тиіс. Қалпына келтіру ағымдағы базаны ауыстырады, сондықтан қажет болса алдымен жаңа сақтық көшірме алыңыз. Тек өзіңіз жасаған сенімді SQL-дампты пайдаланыңыз.

Стекті деректерді сақтап тоқтату үшін `docker compose down` жеткілікті.

## Git және CI

Архивтегі `rental-history.bundle` файлын клондау Git тарихын қалпына келтіреді.

```bash
git clone rental-history.bundle rental
cd rental
git branch feature/rental-devops origin/feature/rental-devops
git log --oneline --all --graph
```

Жариялауға GitHub аккаунты бар ортада бос ашық репозиторий құрыңыз. Клонның `origin` адресін сол репозиторийге өзгертіп, екі тармақты жіберіңіз.

```bash
git remote set-url origin https://github.com/ACCOUNT/REPOSITORY.git
git push -u origin main
git push origin feature/rental-devops
```

GitHub Actions іске қосылғаннан кейін `Rental CI` нәтижесін ашыңыз. Есепке ашық репозиторий URL-ін, контейнер бейнесін жинақтау қадамын және `Container backup, failure and restore` қадамының скриншоттарын тіркеңіз.
