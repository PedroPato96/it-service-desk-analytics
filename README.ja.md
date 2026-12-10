# ITサービスデスク分析（IT Service Desk Analytics）

[Português](README.pt.md) | [English](README.md) | **日本語**

ITサービスデスクの実績を分析するインタラクティブなダッシュボードです。SLA、バックログ、需要、チームの負荷、利用者満足度、そしてハードウェア資産と更新計画を、**3言語（ポルトガル語・英語・日本語）**に対応したStreamlitアプリで可視化します。

> 本プロジェクトは、[Asimov Academy](https://asimov.academy) の **「AIによるデータ分析」トラック**修了（2026年12月）にあたって作成したポートフォリオです。

![ダッシュボードの概要](docs/overview.jpg)

![資産タブ](docs/inventory.jpg)

---

## 課題

**Nimbus Logística S.A.**（架空の企業、従業員約1,800名、5拠点）には毎月約 **480件のITチケット** が寄せられます。経営陣は次の問いに答えたいと考えています。

1. SLAは守られているか？守られていないのはどこで、いつか？
2. ボトルネックとなっているカテゴリやチームはどこか？
3. 需要はいつ発生し、人員配置は追いついているか？
4. 担当者間で負荷は適切に分散されているか？
5. 利用者満足度に最も影響する要因は何か？
6. どの端末から交換すべきか、費用はいくらか？

## 主な結果（全データ、2025年1月～2026年11月）

| 指標 | 値 |
|---|---|
| 分析対象チケット | **11,149件** |
| 解決SLA達成率 | **79.2%**（社内目標：85%） |
| 初回応答SLA達成率 | **91.2%** |
| 解決時間（中央値） | **9.8時間** |
| 一次解決率（FCR） | **74.9%** |
| 平均CSAT | **4.05 / 5** |

**主な発見：**

1. **ERPが最大のボトルネック。** ERPチケットのSLA達成率は35%のみで、全体の79%を大きく下回る。56%がエスカレーションされ、1件あたり平均約1.9回担当が変わる。
2. **2026年3月のネットワーク障害。** 2026年3月9日の週は通常の週より60%多く、その46%がネットワーク関連（VPN障害）。
3. **2026年第3四半期のキャパシティ危機。** 6月に担当者2名が退職した後、8月のSLA達成率は67%まで低下し、平均バックログはほぼ倍増。10月の2名採用により、11月には85%まで回復。
4. **特定担当者への負荷集中。** アプリケーションN2の担当者1名がチーム平均の1.5倍の負荷を抱え、解決にも時間がかかっている（中央値31時間、チームは23時間）。
5. **SLA違反が満足度を下げる。** SLA違反時のCSATは2.8、達成時は4.4。再オープンも同様の影響（2.6対4.1）。
6. **需要は月曜日に集中。** 他の平日より24%多く、9～11時と14～16時にピーク。
7. **一次対応ではチャットが最速。** 中央値5.5時間（ポータルは8.5時間）。

**ハードウェア資産（稼働端末1,860台）：**

8. **古い端末ほど故障が多い。** 使用5年以上の端末は、3年以内の端末の5.8倍のハードウェア関連チケットを生んでいる（100台・年あたり81件対14件）。
9. **欠陥のある機種。** Dell Latitude 5420のハードウェア関連チケットは全体平均の2.5倍。同年代のThinkPad T14 Gen 2はその3分の1程度で、原因は機種にある。現在も216台が稼働中。
10. **サポート切れのWindows 10。** サポート終了（2025年10月14日）から1年以上経った今も、132台がWindows 10のまま。
11. **更新計画。** 即時交換が305台（R$ 233.6万）、12か月以内が598台（R$ 481.3万）。優先度付きリストをダウンロード可能。

**提言：** N1向けERPナレッジベースの整備とチケットごとの単一責任者制、月曜日の増員、担当者別負荷指数のモニタリング、前倒しの人員計画、簡単な依頼でのチャット利用促進、Latitude 5420の優先交換、残るWindows 10端末の即時移行。

> **インサイト** タブの内容はフィルターに応じて **自動計算** されます。期間やカテゴリを変えると文章も更新されます。

## SQL

同じ問いにSQLでも答えています（[`sql/`](sql/)）。データはPython標準のSQLiteに読み込み、各クエリの結果がpandasの結果と一致することをテストで確認しています。

| クエリ | 答える問い | 使っている技法 |
|---|---|---|
| `01_kpis` | 主要KPI | `ROW_NUMBER()` による中央値 |
| `02_sla_by_category` | SLAが崩れている箇所 | 条件付き集計 |
| `03_monthly_trend` | 月次推移 | `LAG()` による前月比 |
| `04_agent_load` | 担当者の負荷（所属チーム比） | `AVG() OVER (PARTITION BY ...)` |
| `05_csat_drivers` | 満足度を下げる要因 | `UNION ALL` と `CASE` |
| `06_weekday_hour` | チケットの発生タイミング | `strftime` |
| `07_hw_rate_by_model` | 100台・年あたりのハードウェア関連チケット | `JOIN`、日付による稼働期間の算出 |
| `08_refresh_plan` | 交換すべき端末 | 連結したCTE、`CASE` による業務ルール |

```bash
python -m src.db                      # data/service_desk.db を作成（DBeaverなどで開けます）
python -m src.db 07_hw_rate_by_model  # クエリを1つ実行して結果を表示
```

## ダッシュボード

| タブ | 内容 |
|---|---|
| 概要 | 前期間比付きの10個のKPI、月次件数×SLA、日次バックログ |
| SLA | 優先度別・カテゴリ別の達成率、解決時間の分布 |
| 需要 | 曜日×時間帯のヒートマップ、カテゴリ・チャネル・部門・拠点別の件数 |
| チーム | 担当者別の負荷、負荷指数、個人別SLAとCSAT |
| 資産 | 端末の使用年数と保証、使用年数別・機種別のハードウェア関連チケット、Windows 10、費用付き更新計画 |
| 満足度 | スコア分布、CSATを下げる要因、月次推移 |
| インサイト | 自動生成された発見、提言、手法 |
| データ | フィルター後データのプレビューとCSVダウンロード |

フィルター：期間、カテゴリ、優先度、チーム、チャネル。言語はサイドバー上部で切り替えられます。

## 技術スタック

- **Python**、**pandas**、**NumPy**：データ生成と指標計算
- **Streamlit**：Webアプリ
- **Plotly**：インタラクティブなグラフ
- **SQL（SQLite）**：主要指標をSQLでも算出
- **pytest**：指標レイヤーのテスト
- **Claude Code**：開発支援

## 開発プロセス

1. **シナリオ設計：** 架空企業、サービスデスク指標（SLA、FCR、バックログ、CSAT）、データに埋め込むパターンの定義。
2. **データ生成：** 季節性、インシデント、キャパシティ危機、ボトルネックを含む再現可能なスクリプト。
3. **探索と指標：** UIから分離し、テストで検証したpandasの指標レイヤー。
4. **ダッシュボード：** フィルター、3言語対応、データに基づくインサイトを備えたStreamlitアプリ。
5. **レビュー：** 数値、KPIの定義、提言の妥当性を確認。

## 構成

```
it-service-desk-analytics/
├── app.py                  # Streamlitダッシュボード
├── data/
│   ├── generate_data.py    # チケットの合成データ生成（シード固定）
│   ├── generate_inventory.py  # 資産データ生成とチケット→端末の紐付け
│   ├── inventory.csv       # 2,315台（廃棄済みを含む）
│   ├── employees.csv       # 従業員1,750名
│   └── tickets.csv         # 生成された11,149件のチケット
├── src/
│   ├── metrics.py          # KPIと集計（pandasのみ）
│   ├── inventory.py        # 資産指標と更新計画
│   ├── db.py               # CSVをSQLiteに読み込み、sql/ のクエリを実行
│   ├── ui.py               # テーマ・CSS・UIコンポーネント
│   └── i18n.py             # ポルトガル語・英語・日本語の翻訳
├── sql/                    # SQLクエリ8本（KPI、SLA、負荷、資産、更新計画）
├── tests/
│   └── test_metrics.py     # 指標・データ・翻訳のテスト
├── .streamlit/config.toml  # テーマ
└── requirements.txt
```

## 実行方法

**Windows（ショートカット）：** `rodar_dashboard.bat` をダブルクリックすると、環境作成・依存関係のインストール・ダッシュボードの起動を自動で行います。

**手動：**

```bash
git clone https://github.com/PedroPato96/it-service-desk-analytics.git
cd it-service-desk-analytics
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt

streamlit run app.py          # http://localhost:8501 でダッシュボードを開く
pytest                        # テストを実行
python data/generate_data.py  # （任意）チケットと資産データを再生成
```

## データ辞書

| 列 | 説明 |
|---|---|
| `ticket_id` | チケットID（INC100000…） |
| `opened_at` / `first_response_at` / `resolved_at` | 起票、初回応答、解決の日時 |
| `status` | Closed、Resolved、In Progress、On Hold、New |
| `priority` | P1（緊急）～P4（低） |
| `category` / `subcategory` | 問題の種類（8カテゴリ、38サブカテゴリ） |
| `channel` | Portal、Email、Phone、Chat、Monitoring |
| `requester_department` / `site` | 依頼者の部門と拠点 |
| `support_level` / `assigned_team` / `assigned_agent` | サポートレベル（N1～N3）、チーム、担当者 |
| `escalated` / `reassignment_count` / `reopened` | エスカレーション、再割当回数、再オープン |
| `sla_*_target_h` / `sla_*_breached` | SLA目標（時間）と違反フラグ |
| `csat_score` | 満足度スコア1～5（空欄＝未回答） |

チケットと資産をつなぐ列：`requester_id`（従業員）と `asset_id`（起票時に使用していた端末）。

**資産（`inventory.csv`）：** `asset_id`、`asset_type`（Laptop/Desktop）、`platform`、`manufacturer`、`model`、`os_version`、`status`（In use、In stock、In repair、Retired）、`purchase_date`、`warranty_end`（36か月）、`retired_date`、`purchase_cost_brl`、`assigned_to`、`department`、`site`。

**更新ルール：** 保証切れで、使用5年以上かつ故障が続く端末または高リスク機種（チケット率が平均の2倍超）、もしくは過去1年にハードウェア関連チケットが3件以上の端末を即時交換。費用は標準後継機の価格で算出。

**SLA目標：** 解決 P1 4時間・P2 8時間・P3 24時間・P4 72時間／初回応答 P1 15分・P2 1時間・P3 4時間・P4 8時間。

## データについて

データは **合成データ** です。企業、人物、チケットはすべて架空のものです。実際のサービスデスクによく見られるパターンを再現するよう生成しているため、実在企業のデータを公開することなく分析の全体像を示せます。

## 今後の展開

- 人員計画のための週次件数予測（時系列分析）
- LLMによる説明文からのチケット自動分類
- Streamlit Community Cloudへのデプロイ

## 作成者

**Pedro Ricardo**（Asimov Academy「AIによるデータ分析」修了、2026年）

[GitHub](https://github.com/PedroPato96)

[MIT](LICENSE) ライセンス。
