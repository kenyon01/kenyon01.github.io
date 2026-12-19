---
layout: post
title: "Qlib 回测入门：用 LightGBM 做沪深 300 选股，算清扣费后收益"
description: "从 Windows 环境、Alpha158 配置到导出每日净值，用 140 个交易日的实测结果，区分策略收益、超额收益与最大回撤。"
date: 2026-12-19
topic: quant
chapter_order: 50
tags: [Qlib, LightGBM, 量化回测, 沪深300]
reading_time: 8
visibility: public
published: true
---

## 先看一笔容易算错的账

我第一次看这组结果时，最值得追问的是这两个数字。年初给模拟账户放入 1 亿元，7 月底账户里有约 1.1491 亿元。选股模型到底贡献了多少？

先把同一段时间的沪深 300 指数也按初始净值 1 计算。

| 2020 年 1 月 2 日至 7 月 31 日 | 实测结果 |
|---|---:|
| 交易日 | 140 天 |
| 策略期末净值（扣费后） | 1.149143 |
| 沪深 300 期末净值 | 1.146089 |
| 两者累计收益率之差 | 0.3054 个百分点 |
| 策略净值最大回撤 | −18.57% |
| 累计模拟交易费用 | 约 268.89 万元 |

以相同本金折算，策略比跟踪指数的无费用基准多了约 30.54 万元。这个差额包含选股、仓位和交易时点的共同影响。只看账户赚到的 1491 万元，很容易高估模型的作用。

下面从空目录开始跑一遍。最后用每日账户余额核对净值，这样即使数据版本不同，也能检查自己的计算有没有错。

## 1. 准备 Python 和日线数据

在 Windows 的 PowerShell 中新建工作目录。这里使用安装好的 [Microsoft Qlib](https://github.com/microsoft/qlib)，工作目录放在源码仓库外，避免 Python 优先加载尚未编译的本地源码。

```powershell
mkdir qlib-demo
cd qlib-demo
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pyqlib==0.9.8 lightgbm==4.7.0 mlflow==3.12.0
.\.venv\Scripts\python.exe -c "from qlib.data import D; print('Qlib OK')"
```

这是本次运行环境里三个主要包的版本。安装包名是 `pyqlib`，代码里用 `import qlib`。如果报错找不到 `qlib.data._libs.rolling`，先检查 `python -c "import qlib; print(qlib.__file__)"` 实际加载了哪份代码，执行时也要用上面的虚拟环境解释器。

**还需要一份 Qlib 二进制格式的中国市场日线数据。** 可以按[项目的数据准备说明](https://github.com/microsoft/qlib#data-preparation)选择数据源，也可以查看[社区数据发布页](https://github.com/chenditc/investment_data/releases)。下载前确认覆盖 2018 至 2020 年，包含历史沪深 300 成分股、指数和个股行情。把可信数据解压到独立目录，下面三项应当直接位于数据根目录下。

```text
cn_data/
  calendars/day.txt
  instruments/csi300.txt
  features/sh000300/close.day.bin
```

如果数据放在其他地方，记得同时修改下面的检查路径和下一节的 `provider_uri`。

```powershell
$root = "$HOME/.qlib/qlib_data/cn_data"
Get-Content "$root/calendars/day.txt" -First 1
Get-Content "$root/calendars/day.txt" -Last 1
Get-Content "$root/instruments/csi300.txt" -First 3
Test-Path "$root/features/sh000300/close.day.bin"
```

我的数据日历截至 2020 年 9 月 25 日，所以把回测结束时间放在 8 月初。最后一条命令应该输出 `True`，但它只能证明指数文件存在，个股缺失值还要看运行日志。

## 2. 保存一份能直接运行的配置

把下面完整内容保存为工作目录下的 `csi300_demo.yaml`。第一次运行先看懂三件事。

1. **用什么训练。** Alpha158 从行情中计算特征，LightGBM 根据历史样本学习打分。策略只用分数排列股票，分数为 0.1 不能直接解读为预期上涨 10%。
2. **哪段时间能用。** 2018 年训练，2019 年用来决定何时停止训练，2020 年前七个月留给回测。训练和验证都提前几天结束，给依赖未来价格的标签留出时间。更换预测周期时要按交易日重新检查边界。
3. **分数怎样变成持仓。** [TopkDropoutStrategy](https://qlib.readthedocs.io/en/latest/component/strategy.html) 以 50 只股票为目标，常规调仓时计划替换 5 只。首次建仓、停牌或涨跌停都可能让实际成交数发生变化。

```yaml
qlib_init:
    provider_uri: "~/.qlib/qlib_data/cn_data"
    region: cn
    kernels: 1
market: &market csi300
benchmark: &benchmark SH000300
data_handler_config: &data_handler_config
    start_time: 2018-01-01
    end_time: 2020-08-01
    fit_start_time: 2018-01-01
    fit_end_time: 2018-12-26
    instruments: *market
port_analysis_config: &port_analysis_config
    strategy:
        class: TopkDropoutStrategy
        module_path: qlib.contrib.strategy
        kwargs:
            signal: <PRED>
            topk: 50
            n_drop: 5
    backtest:
        start_time: 2020-01-01
        end_time: 2020-08-01
        account: 100000000
        benchmark: *benchmark
        exchange_kwargs:
            limit_threshold: 0.095
            deal_price: close
            open_cost: 0.0005
            close_cost: 0.0015
            min_cost: 5
task:
    model:
        class: LGBModel
        module_path: qlib.contrib.model.gbdt
        kwargs:
            loss: mse
            colsample_bytree: 0.8879
            learning_rate: 0.2
            subsample: 0.8789
            lambda_l1: 205.6999
            lambda_l2: 580.9768
            max_depth: 8
            num_leaves: 210
            num_threads: 2
            num_boost_round: 60
            early_stopping_rounds: 10
    dataset:
        class: DatasetH
        module_path: qlib.data.dataset
        kwargs:
            handler:
                class: Alpha158
                module_path: qlib.contrib.data.handler
                kwargs: *data_handler_config
            segments:
                train: [2018-01-01, 2018-12-26]
                valid: [2019-01-01, 2019-12-26]
                test: [2020-01-01, 2020-08-01]
    record:
        - class: SignalRecord
          module_path: qlib.workflow.record_temp
          kwargs:
            model: <MODEL>
            dataset: <DATASET>
        - class: SigAnaRecord
          module_path: qlib.workflow.record_temp
          kwargs:
            ana_long_short: False
            ann_scaler: 252
        - class: PortAnaRecord
          module_path: qlib.workflow.record_temp
          kwargs:
            config: *port_analysis_config
```

这里的 `&market` 给股票池起了一个可复用的名字，`*market` 引用它。修改股票池时还要单独检查基准。修改回测日期时，同步检查数据范围、`segments.test` 和 `backtest`。本例结束日 8 月 1 日是周六，所以最后一行账户记录落在 7 月 31 日。

## 3. 启动训练和回测

在保存 YAML 的目录里运行以下命令。只执行自己检查过的配置，Qlib 会按配置加载 Python 类。

```powershell
$env:OPENBLAS_NUM_THREADS = "1"
$env:MLFLOW_ALLOW_FILE_STORE = "true"
.\.venv\Scripts\qrun.exe .\csi300_demo.yaml
```

我最初用 8 个进程加载数据，OpenBLAS 连续报告内存分配失败。上面的配置把 Qlib 数据进程降到 1，LightGBM 线程设为 2，并限制了 OpenBLAS 线程数。MLflow 的环境变量用于允许本例将实验记录写到本地 `mlruns` 目录。

这次从启动到结束约 2 分 10 秒。运行时我会看三个位置。

- 看到 `Loading data Done`，说明已完成数据加载。
- 看到 `best iteration`，说明已选出验证集表现最好的迭代轮次。这次是第 2 轮，配置里的 60 是上限。
- 看到 `backtest loop` 走完 140 天，并保存 `port_analysis_1day.pkl`，再核对进程是否正常退出。仅有模型训练分数还不能说明回测已经完成。

## 4. 把每日净值导出为 CSV

在工作目录新建 `export_nav.py`。下面的程序会列出本地日频报告，如果存在多次实验，就按日志里 `Recorder` 后面的 ID 选择。只加载自己生成且可信的 pickle 文件。

```python
from pathlib import Path
import numpy as np
import pandas as pd

reports = sorted(Path("mlruns").rglob("report_normal_1day.pkl"))
if not reports:
    raise SystemExit("没有找到日频报告，请检查当前目录和回测日志")
for i, path in enumerate(reports):
    print(i, path)
idx = int(input("输入报告序号：")) if len(reports) > 1 else 0
path = reports[idx]
df = pd.read_pickle(path).sort_index()
cols = ["return", "cost", "bench", "account"]
if df.empty or df[cols].isna().any().any():
    raise ValueError("账户或收益数据不完整，请先检查行情")

initial_cash = 100_000_000  # 与 YAML 中的 account 保持一致
df["net_return"] = df["return"] - df["cost"]
df["nav"] = (1 + df["net_return"]).cumprod()
df["benchmark_nav"] = (1 + df["bench"]).cumprod()
peak = df["nav"].cummax().clip(lower=1)
df["drawdown"] = df["nav"] / peak - 1
np.testing.assert_allclose(df["nav"], df["account"] / initial_cash)

last = df.iloc[-1]
print("交易日", len(df))
print("策略累计收益", format(last["nav"] - 1, ".2%"))
print("基准累计收益", format(last["benchmark_nav"] - 1, ".2%"))
print("累计收益率差（百分点）", round(100 * (last["nav"] - last["benchmark_nav"]), 4))
print("最大回撤", format(df["drawdown"].min(), ".2%"))
df.to_csv("daily-" + path.parents[2].name + ".csv", encoding="utf-8-sig")
```

```powershell
.\.venv\Scripts\python.exe .\export_nav.py
```

用 Excel 打开生成的 CSV，选日期、`nav` 和 `benchmark_nav` 三列画折线图。再单独画一条 `drawdown` 曲线，就能看到持有过程中最难熬的一段。

这里有两个容易踩的坑。第一，`return` 是费前日收益率，`cost` 是当日费用率，扣费后再逐日复利。账户余额已经扣过费用，不能从余额里再减一次累计费用。第二，回撤要相对截至当天的历史最高净值计算，初始净值 1 也要计入。程序逐日校验了净值与账户余额的关系。

## 5. 为什么终端显示的最大回撤只有 4.55%？

先看终端表格上方那行英文。Qlib 在这次运行里分别输出了基准、费前超额和费后超额三组统计。

| 日频统计对象 | 年化收益率 | 信息比率 | 最大回撤 |
|---|---:|---:|---:|
| 费前超额 | 5.52% | 0.690 | −3.89% |
| 费后超额 | 0.87% | 0.108 | −4.55% |

`excess return with cost` 先用策略日收益减去费用率和基准日收益。本次版本默认把这串日差额累加，再计算回撤。它回答的是策略相对指数一度落后了多少。从账户持有人的角度看，实际要承受的是策略净值从高点下跌 **18.57%**。

同样，0.87% 是日超额收益按算术口径年化的结果。开头的 0.3054 个百分点来自两个期末复利净值相减，覆盖的是 140 个交易日。两者的时间跨度和算法都不同。

## 下一次实验只改一个参数

把配置复制为 `csi300_drop2.yaml`，只把 `n_drop` 从 5 改成 2，再运行一次。

```powershell
.\.venv\Scripts\qrun.exe .\csi300_drop2.yaml
.\.venv\Scripts\python.exe .\export_nav.py
```

比较两份 CSV 的期末 `total_cost`、平均 `turnover`、期末 `nav` 和最小 `drawdown`。如果成本降低了，净值却没提高，可以对照持仓报告 `positions_normal_1day.pkl`，看看较慢的换仓是否也延迟了买入排名上升的股票。这是待验证的问题，本文只报告了每次计划替换 5 只的结果。

还有一条必须保留的实验限制。日志提示部分收盘价缺失，复权因子文件缺失或含空值，模拟器使用复权价下单，未执行 100 股整数手约束。要进一步评价策略，先排查这些数据问题，再用一段未参与调参的行情复验。七个月的数据足以练习读懂回测报告，无法证明选股能力可以长期延续。
