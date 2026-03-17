## Инструкция по запуску

```docker compose build``` - сборка образа

```docker compose run --rm --service-ports  locust locust -f  tests/locustfile.py --host=http://api:8000 --web-port 8089``` - нагрузочное тестирование. После запуска перейти по ссылке ```http://127.0.0.1:8089/```

```docker compose run --rm -e REDIS_HOST=redis api sh -c   "coverage run -m pytest tests/ -vv && coverage report && coverage html"``` - проверка покрытия. отрабатывают все тесты. Результыт можно посмотреть, открыв в браузере ```htmlcov/index.html```


## Результаты в виде отчетов
- Результаты нагрузки 50 пользователей - ```reports/```
- Результаты покрытия - ```htmlcov/```
