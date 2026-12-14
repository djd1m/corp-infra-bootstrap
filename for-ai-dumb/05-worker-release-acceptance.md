# Приёмка worker release — точные шаги

Здесь проверяется подготовленный release. Узел не активируется. Прочитайте
[контракт приёмки](../for-humans/07-worker-release-acceptance.md).

## Шаг 1 — получить неизменяемые входные данные

Release engineer предоставляет абсолютный путь к шести checkout и внешней
selected.json с шестью конечными SHA. POP фиксируется последним; selected.json
хранится вне репозиториев. Не угадывайте отсутствующие пути или SHA.
Do not guess. При отсутствии данных: STOP и сообщите, чего не хватает.

```bash
read -r -p 'Абсолютный путь к шести исходникам: ' RELEASE_SOURCES
read -r -p 'Абсолютный путь к selected.json: ' RELEASE_SELECTION
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-contract.py" \
  --sources "$RELEASE_SOURCES" --release "$RELEASE_SELECTION"
```

Expected output — ожидаемый вывод: JSON с `outcome` равным `COHORT_VERIFIED`
и `readiness` равным `UNVERIFIED`, exit 0. Exit 1 означает несовместимость или
drift входных данных. Exit 2 означает невозможность проверки, включая отсутствие
PyYAML. В обоих случаях: STOP; не меняйте refs, не копируйте marker и не
устанавливайте dependency без проверенного release environment.

## Шаг 2 — подготовить и повторно проверить отдельный неактивный пакет

Инженер предоставляет новые пути назначения с существующими protected parents.

```bash
read -r -p 'Абсолютный НОВЫЙ путь пакета: ' RELEASE_PACKET
read -r -p 'Абсолютный НОВЫЙ путь неактивных checkout: ' RELEASE_IMPORTED
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-bundle.py" export \
  --release "$RELEASE_SELECTION" --sources "$RELEASE_SOURCES" \
  --destination "$RELEASE_PACKET" --check
```

Ожидается: PENDING_EXPORT и UNVERIFIED. Иначе STOP.

```bash
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-bundle.py" export \
  --release "$RELEASE_SELECTION" --sources "$RELEASE_SOURCES" \
  --destination "$RELEASE_PACKET" --yes
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-bundle.py" export \
  --release "$RELEASE_SELECTION" --sources "$RELEASE_SOURCES" \
  --destination "$RELEASE_PACKET" --yes
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-bundle.py" import \
  --packet "$RELEASE_PACKET" --destination "$RELEASE_IMPORTED" --check
```

Ожидаются по порядку EXPORTED, EXISTS_VERIFIED, PENDING_IMPORT; readiness остаётся
UNVERIFIED, каждый exit равен 0. Иначе STOP; сохраните packet и журналы.

```bash
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-bundle.py" import \
  --packet "$RELEASE_PACKET" --destination "$RELEASE_IMPORTED" --yes
python3 "$RELEASE_SOURCES/pop-agents/scripts/worker-release-bundle.py" import \
  --packet "$RELEASE_PACKET" --destination "$RELEASE_IMPORTED" --yes
python3 "$RELEASE_IMPORTED/pop-agents/scripts/worker-release-contract.py" \
  --sources "$RELEASE_IMPORTED" --release "$RELEASE_SELECTION"
```

Ожидаются IMPORTED_INACTIVE, EXISTS_VERIFIED, COHORT_VERIFIED; каждый exit равен 0,
readiness UNVERIFIED. Иначе STOP. Не удаляйте изменённый checkout ради успешного
повтора. Неудачная операция должна сохранить прежний принятый каталог; инженер
исследует drift или ошибку публикации на fixture и повторяет проверку.

## Шаг 3 — собрать оставшиеся доказательства

Получите authoritative private G-09 и G-16 для конечного POP SHA. Нет ключа,
checkout запрещён или 403: сообщите CI PENDING; STOP promotion. Local proof
учитывается отдельно.

Для runtime acceptance требуются проверенный private prechange inventory,
producing live check перед каждым изменением, manifests-driven backup capture/
pull/publication, independent scratch restore, фактическое чтение metrics/
heartbeat, negative ingress checks и реальный ответ агента. Повторите одобренные
install/check процедуры и подтвердите стабильные config hashes, timers и
registrations. Эти source checks не доказывают runtime readiness. Пользуйтесь
проверенной stage-specific инструкцией; не активируйте services из этого файла.

Запишите границу мониторинга: текущая схема предназначена для доверенного
worker того же владельца. IP/Bearer не проверяют `node_id` каждого remote_write
payload. Shared Prometheus и single-tenant Loki read не дают per-node isolation.
Own-node samples не доказывают multi-tenant защиту. Не отправляйте поддельные
чужие series в production. Если требуются недоверенные tenants: STOP и передайте
инженеру требование отдельной архитектуры и изолированной приёмки.

Результат машинного `offsite-scratch` учитывайте только в его указанной области
download/scratch restore с настоящим elapsed time. Не называйте его human full
DR, не приписывайте human identity и не заполняйте human DR journal. Полное
восстановление приложений, вход и business checks принимаются человеком отдельно.

Отдельно подтвердите inference выбранной моделью: успешные doctor, diagnostic
response или registration его не доказывают. При отсутствии vendor login/auth
результат inference остаётся UNVERIFIED, даже если локальный агент работает.

Для согласованного capture с `--skip-retention` проверьте передачу
`BK_SKIP_RETENTION=1` в OpenProject/BookStack dump hooks и сохранность прежних
дампов. Обычная retention без флага сохраняется; canonical existing-S3 передаёт
этот режим автоматически. Проверяйте это на fixtures, без запуска DB hooks
в production ради теста.

Для dz-harness-hub-78 оставьте TD-IAM-78 OPEN даже при успешной публикации.
Debt acceptance не подтверждает writer no-delete или reader read-only.
Другие узлы не наследуют это исключение.

При отказе: STOP нового stage, сохраните доказательства и используйте проверенный
rollback по source/config/unit inventory. Не удаляйте snapshots, versions или
receipts; не ослабляйте controls и не запускайте in-place restore. Main остаётся
неизменным до успешной приёмки release и одобрения владельца.
