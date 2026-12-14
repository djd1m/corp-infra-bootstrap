# Приёмка согласованного release и рабочего узла

Используйте [человеческий контракт приёмки](../for-humans/07-worker-release-acceptance.md)
как список необходимых доказательств. Совместимость исходников и готовность узла
— отдельные результаты; сохраняйте оба в протоколе.

Фиксируйте commits в порядке зависимостей: bootstrap → security/VPN/backup →
ent-infra → POP. Сначала обновите canonical refs security/ent, затем пять G-09
и две G-16 ссылки POP. CI получает POP commit события workflow. После фиксации
POP создайте release JSON с шестью SHA вне всех шести репозиториев. Репозиторий
не должен содержать ссылку на собственный будущий commit.

Запустите read-only helper worker-release-contract из POP для шести checkout и
внешней release JSON. Он сверяет девять workflow pins, committed library bytes
и version, точные HEAD и tracked drift. Нужен PyYAML; невозможность проверки —
exit 2, а не приёмка. Выполните bundle export/import checks и идемпотентные
повторы, сохранив готовность узла UNVERIFIED. Сохраните suites и authoritative
private G-09/G-16 именно конечного POP SHA; checkout 403 или отсутствие ключей
оставляют CI неподтверждённым.

Перед runtime mutation сохраните private config/unit/timer/source inventory и
выполните producing live check. Докажите manifests-driven backup capture/pull/
publication, independent scratch restore, central metrics/heartbeat readback,
запрет неразрешённого ingress и реальный ответ агента. Повторите поддерживаемые
installs и подтвердите стабильную generated configuration без дублирующих
registrations. Drift, отказ публикации, retry и сохранность прежнего release
проверьте в изолированных fixtures; не вносите drift в production. Source suite
или ready marker сами по себе недостаточны.

Принимайте текущий monitoring только для доверенного owner worker. IP/Bearer
не валидируют `node_id` каждого remote_write payload; shared Prometheus и
single-tenant Loki queries не обеспечивают per-node data isolation. Укажите это
ограничение в протоколе. Own-node selectors не являются multi-tenant защитой.
Не проверяйте spoof чужих series в production; используйте изолированную
fixture. Требование недоверенных tenants требует отдельной архитектуры приёмки.

Машинный `offsite-scratch` подтверждает только свой явно указанный download/
scratch-restore scope с реальным elapsed time. Не называйте его human full DR,
не присваивайте human identity и не заполняйте human DR journal. Приложения,
пользовательский вход и business checks требуют отдельной человеческой приёмки.

Отдельно подтвердите inference выбранной моделью: успешные doctor, diagnostic
response или registration его не доказывают. При отсутствии vendor login/auth
результат inference остаётся UNVERIFIED, даже если локальный агент работает.

Для согласованного capture с `--skip-retention` проверьте передачу
`BK_SKIP_RETENTION=1` в OpenProject/BookStack dump hooks и сохранность прежних
дампов. Обычная retention без флага сохраняется; canonical existing-S3 передаёт
этот режим автоматически. Проверяйте это на fixtures, без запуска DB hooks
в production ради теста.

Для разрешённого владельцем исключения сохраните identifier, scope и
неподтверждённый claim. TD-IAM-78 разрешает только документированный debt mode
своего пилота; оставляйте IAM debt открытым, даже если фактические публикация
S3 и восстановление прошли.

При отказе сохраните доказательства и остановите затронутый новый writer/stage.
Восстановите прежние source/config/unit bindings по inventory и проверьте live
schedule. Не удаляйте backup objects/versions и не ослабляйте controls для
прохождения rollback. Сохраняйте старый и новый packets в отдельных каталогах;
не перезаписывайте локальные checkout changes и не меняйте main до успешной
приёмки release и одобрения владельца.
