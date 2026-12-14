# Приёмка согласованного worker release

Пакет исходников и работающий узел принимаются отдельно. Bundle export/import,
идемпотентный повтор и G-09 не подтверждают рабочую публикацию S3, доставку
метрик или ответы агента.

## Сборка без самоссылочного SHA

1. Зафиксируйте bootstrap. Затем security, VPN и backup; ent-infra идёт после
   них, POP — последним. Security и ent-infra закрепляют SHA bootstrap. POP
   закрепляет пять sibling SHA в G-09 и те же ent-infra/VPN SHA в G-16.
2. Собственный POP checkout в CI использует commit запуска workflow. Не
   записывайте SHA будущего POP commit в его собственное дерево.
3. После последнего commit запишите внешнюю release JSON: schema_version 1,
   release_id, library_version и repositories всех шести имён, с commit и URL.
   SHA этой JSON и точные commits включите в протокол приёмки. Не меняйте
   существующий пакет, main или runtime во время подготовки кандидата.
4. Выполните в POP `scripts/worker-release-contract.py --sources /path/to/sources
   --release /path/to/selected.json`. Нужен Python с PyYAML. Проверка читает
   committed workflows, сверяет девять sibling refs, Git HEAD каждого checkout,
   отсутствие tracked drift и шесть library copies. Затем выполните штатный
   bundle export/import сначала с `--check`, затем с `--yes`; повтор должен
   вернуть EXISTS_VERIFIED, а readiness остаться UNVERIFIED.
5. Сохраните локальные suites и authoritative private CI именно конечного POP
   SHA. Проверяйте G-09 и G-16; недоступные credentials, 403 или checkout failure
   означают PENDING/FAIL. Зелёный CI другого SHA не заменяет этот результат.

## Приёмка узла

Перед каждым изменением — producing script `--check` и private prechange inventory:
точные source/config hashes, loaded units/drop-ins, timers и marker/live verdicts.
Порядок неизменен: security → VPN → backup → ent-infra → POP.

Backup принимается после manifests-driven capture, encrypted pull, фактической
публикации, independent reader и scratch restore с совпавшими hashes. После
этого нужны fresh metric/heartbeat readback, negative ingress checks и реальный
ответ агента выбранной моделью. Исторический drill, marker или staged source
сами по себе не подтверждают эти операции.

Текущий monitoring contract рассчитан на доверенный worker того же владельца.
Он не обеспечивает multi-tenant изоляцию: source IP и Bearer ограничивают доступ,
но не проверяют `node_id` в каждом remote_write payload. Shared Prometheus read
и single-tenant Loki read не изолируют данные по узлам. Own-node фильтры и
проверки samples не доказывают защиту от злонамеренного worker. Не отправляйте
поддельные чужие series в production ради проверки; такие эксперименты проводят
только на изолированной fixture. Для недоверенных tenants нужен отдельный
согласованный протокол изоляции и его приёмка.

Машинный `offsite-scratch` — ограниченная проверка ciphertext download и
scratch restore с фактическим временем и scopes receipt. Он не подтверждает
полное восстановление приложений, вход пользователей, business checks или
человеческий full DR. Такой результат не записывают в human DR journal от имени
человека. Full DR имеет отдельную человеческую приёмку и не заменяется marker
или машинным restore двух выбранных файлов.

Отдельно подтвердите inference выбранной моделью: успешные doctor, diagnostic
response или registration его не доказывают. При отсутствии vendor login/auth
результат inference остаётся UNVERIFIED, даже если локальный агент работает.

Для согласованного capture с `--skip-retention` проверьте передачу
`BK_SKIP_RETENTION=1` в OpenProject/BookStack dump hooks и сохранность прежних
дампов. Обычная retention без флага сохраняется; canonical existing-S3 передаёт
этот режим автоматически. Проверяйте это на fixtures, без запуска DB hooks
в production ради теста.

Повторите разрешённые installs и проверки: второй запуск сохраняет принятые
source/config hashes и расписание, не создаёт дублирующих units/registrations и
производит действительные live checks. В отдельном fixture проверьте drift,
отказ публикации и восстановление после него. На production ради теста drift
не вносите. Сохраните фактические commands, exit codes, hashes и ограничения.

TD-IAM-78 — отдельное открытое исключение только для dz-harness-hub-78.
OWNER_ACCEPTED_DEBT не означает IAM PASS и не распространяется на новые узлы.
Фактическую публикацию S3 учитывайте отдельно от неподтверждённых effective
writer no-delete / reader read-only прав.

## Откат и отказ

При отказе gate не продвигайте следующий stage. Сохраните логи и immutable
packets; исправьте причину и повторите тот же bounded check. Import отказывается
перезаписывать dirty checkout, иной release или повреждённый packet. Для нового
кандидата используйте новый каталог; предыдущий принятый пакет сохраняется.

Runtime rollback выполняйте по prechange inventory: остановите только новые
per-node writers, восстановите прежние source/unit/config bindings и проверьте
прежнее расписание и producing live checks. Не удаляйте snapshots, S3 versions,
repositories или receipts; не ослабляйте IAM/ingress и не переносите cloud
credentials на worker. In-place restore остаётся отдельной человеческой операцией.
