# corp-infra-bootstrap

**EN.** Umbrella repository of the corp-infra set: environment recon, the
canonical shell library, deployment profiles and the five-stage bootstrap of a
corporate infrastructure on a bare VPS.

**RU.** Умбрелла-репозиторий набора corp-infra: разведка окружения, каноническая
shell-библиотека, профили развёртывания и пятиэтапный bootstrap корпоративной
инфраструктуры на голом VPS.

---

## Что это

`corp-infra-bootstrap` — единственная точка входа в набор из шести репозиториев,
который превращает чистый VPS в рабочую корпоративную инфраструктуру: git,
Mattermost, трекер, вики, сайт, VPN, обратный прокси, мониторинг, бэкапы и
AI-оператор.

Эта репа сама почти ничего не устанавливает. Она отвечает за **оркестрацию**:

- **разведка** (`recon.sh`) — единственный источник фактов об окружении;
- **профили** (`profiles/*.json`) — сколько чего влезает в машину, с честной
  арифметикой RAM и диска;
- **каталог провайдеров** (`providers/*.json`) — ограничения площадки как
  конфиг, а не как код;
- **общая библиотека** (`lib/common.sh`) — каноникал, который вендорится в
  остальные пять реп;
- **машина состояний** (`bootstrap.sh`) — жёсткий порядок этапов и правило
  перехода между ними.

## Роль умбреллы: порядок пяти этапов

Порядок зафиксирован и не настраивается (ADR-012 §2).

| # | Этап | Репозиторий | Что делает | Маркер |
|---|---|---|---|---|
| 1 | `security` | `corp-infra-security` | Базлайн хоста: sshd, ufw, fail2ban, unattended-upgrades, sysctl, auditd; генерация age-ключа и escrow | `security.hardened`, `secrets.escrow.ok` |
| 2 | `vpn-proxy` | `corp-infra-vpn-proxy` | WireGuard-хаб и два Caddy: публичный и внутренний (только через VPN). Для worker — действующий VPN или WireGuard peer без Caddy | `vpn.ready`, `proxy.ready` для хаба, `worker-network.ready` для worker |
| 3 | `backup` | `corp-infra-backup` | restic 3-2-1, локальный репозиторий плюс offsite, таймеры, учения | `backup.ready` |
| 4 | `ent-infra` | `corp-infra-ent-infra` | GitLab, Mattermost, трекер, вики, сайт, observability — по составу профиля | `ent-infra.<svc>.installed` |
| 5 | `pop-agents` | `corp-infra-pop-agents` | AI-оператор `opsagent` с минимальными правами и runbooks | `agents.ready` |

**Почему бэкап третьим, а не последним.** Инфраструктура бэкапа готова *до*
появления данных. Сервис попадает в бэкап в момент установки, а не «когда-нибудь
потом» — момент, который на практике не наступает.

**Правило перехода.** Этап N+1 не стартует, пока маркер этапа N не равен `ok`
**и** живой `--check` соответствующей репы не вернул 0. Маркер — это заявление,
а не доказательство: реальность дрейфует от маркеров при любом ручном
вмешательстве (INV-BS-1, INV-GLOBAL-2).

## Быстрый старт

```bash
git clone https://github.com/<org>/corp-infra-bootstrap.git /opt/corp-infra/bootstrap
/opt/corp-infra/bootstrap/scripts/recon.sh --json | python3 -m json.tool
sudo /opt/corp-infra/bootstrap/scripts/bootstrap.sh --profile core-16 \
    --domain example.com
```

Первая команда ничего не меняет: `recon.sh --json` только измеряет хост и
печатает JSON. Начните с неё — она же скажет, какой профиль рекомендован и что
мешает установке (`judgments.blockers[]`).

Подробный разбор — [`for-humans/01-quickstart.md`](for-humans/01-quickstart.md).

## Проверка рабочего узла перед установкой

Из установленного комплекта одной версии выполните

```bash
sudo /opt/corp-infra/bootstrap/scripts/recon.sh --worker-candidate
```

Команда читает локальные данные и печатает JSON без записи состояния. Для
нового узла она проверяет сначала `ordinary-worker-v1`, затем
`ordinary-worker-small-v1`. При повторном запуске сохраняется профиль из
`state.json`. Код 0 и поле `judgments.profile_recommended` означают, что
профиль проходит проверку ресурсов. Если поле пустое, изучите
`judgments.blockers` и `judgments.warnings`. В отчёт входят сведения о
Docker и известных серверных контейнерах, включая остановленные. Инвентаризация
частичная. Перед первым применением проверьте назначение сервера и другие
нагрузки, явно передайте выбранный `--profile` и `--worker-dedicated-host`.

`facts.network.vpn_candidates` перечисляет поднятые туннельные интерфейсы.
Пустой список означает, что таких интерфейсов не обнаружено, а `null` —
что данные недоступны. Выберите подходящий VPN по инструкции в
[профилях](profiles/README.md). Связь с хабом проверяет сетевой этап.

### Проверка перед продолжением и после перезагрузки

```bash
sudo /opt/corp-infra/bootstrap/scripts/bootstrap.sh --check --require-ready
```

Код 0 означает совпадение всех пяти маркеров с живыми проверками. Код 1
означает ошибку или расхождение, код 2 — незавершённый этап либо нехватку
данных. Обычный `--check` сохраняет прежний режим диагностики чистого хоста.
После устранения причин используйте `--from` с первым указанным незавершённым
этапом. При продолжении установщик обновляет инвентаризацию worker и сверяет
предыдущие этапы. Отдельно подтвердите восстановление из резервной копии и
доступность приложений для разрешённых клиентов.

## Профили

Числа — из технической архитектуры, не из головы. `Σ steady` — установившееся
потребление, `Σ cap` — сумма жёстких лимитов.

| Профиль | vCPU / RAM / Диск | Состав | Σ steady | Σ cap | Трекер |
|---|---|---|---|---|---|
| `all-in-one-32` | 8 / 32 GB / 500 GB | всё, включая OpenProject | 19.28 GB (60 %) | 28.90 GB (90 %) | OpenProject CE |
| **`core-16`** (по умолчанию) | 8 / 16 GB / 350 GB | всё, кроме OpenProject; GitLab memory-constrained | 11.08 GB (69 %) | 16.40 GB (102.5 %) | GitLab issues |
| `two-vps-split-a` | 8 / 16 GB / 350 GB | узел «git»: GitLab и CI | 11.18 GB (70 %) | 16.23 GB (101 %) | — |
| `two-vps-split-b` | 4 / 15 GB / 210 GB | узел «apps»: Mattermost, OpenProject и остальные сервисы без GitLab/CI | 9.03 GB (60 %) | 15.10 GB (101 %) | OpenProject CE |

В текущем `two-vps-split-b` корпоративный сайт временно помечен `external` и
остаётся на существующем внешнем хостинге; этот VPS его не публикует.

`minimal-8` **не поддерживается**: GitLab на 8 GB выживает только с
memory-constrained тюнингом и не оставляет места ни на что. Документированный
путь для 8 GB — Gitea/Forgejo вместо GitLab, но это другой продукт и другое
решение.

Проверить арифметику можно, ничего не устанавливая:

```bash
./scripts/sizing-check.sh --static --all
```

Подробнее — [`for-humans/02-profiles.md`](for-humans/02-profiles.md).

Обезличенные high-level и low-level шаблоны текущей архитектуры:
[`for-humans/05-architecture-diagrams.md`](for-humans/05-architecture-diagrams.md).
План восстановления всех сервисов на replacement VPS:
[corp-infra-backup/for-humans/04-dr-runbook.md](https://github.com/djd1m/corp-infra-backup/blob/main/for-humans/04-dr-runbook.md).

## Куда идти дальше — четыре трека

| Трек | Кому | Начать с |
|---|---|---|
| Люди | администратору, который ставит всё руками | [`for-humans/00-overview.md`](for-humans/00-overview.md) |
| AI, сильная модель | агенту, который умеет планировать и восстанавливаться после ошибок | [`for-ai-smart/00-goals.md`](for-ai-smart/00-goals.md) |
| AI, слабая модель | агенту, которому нужны точные команды и STOP-гейты | [`for-ai-dumb/00-start-here.md`](for-ai-dumb/00-start-here.md) |
| Любой AI | канонический вход, выбор трека, инварианты | [`AGENTS.md`](AGENTS.md) |

## Проверка «всё ли на месте»

```bash
sudo ./scripts/doctor.sh
```

Запускает `recon.sh --check`, `sizing-check.sh --check`, `sync-lib.sh --check` и
`bootstrap.sh --check`, печатает сводную таблицу. Ничего не меняет. Код выхода:
0 — всё зелено, 1 — что-то провалено, 2 — что-то не удалось проверить.
`sudo` здесь нужно только для чтения operational state под
`/var/lib/corp-infra`, который на установленном хосте закрыт от обычного
пользователя.

## Соседи

- Предыдущего этапа нет — этот репозиторий открывает цепочку.
- Следующий этап: [corp-infra-security](https://github.com/djd1m/corp-infra-security/blob/main/README.md) — базлайн хоста,
  ufw с цепочкой DOCKER-USER, секреты sops+age.

Версия репозитория: `1.0.0`. Библиотека: `lib/VERSION` — канонический экземпляр,
из которого `scripts/sync-lib.sh` раздаёт байт-идентичные копии (гейт G-09).

## Лицензия

MIT — см. [`LICENSE`](LICENSE).

Worker releases: [exact-cohort and runtime acceptance](for-humans/07-worker-release-acceptance.md), [smart AI](for-ai-smart/09-worker-release-acceptance.md), [step-by-step AI](for-ai-dumb/05-worker-release-acceptance.md).
