import pandas as pd

import main


def test_main_stops_on_critical_issues(monkeypatch):
    sample_df = pd.DataFrame({
        "quantity": [2],
        "unit_price": [100],
    })

    monkeypatch.setattr(main, "load_data", lambda _: sample_df)

    analysis_called = False

    def fake_analyze_sales(df):
        nonlocal analysis_called
        analysis_called = True

    monkeypatch.setattr(main, "analyze_sales", fake_analyze_sales)

    main.main()

    assert analysis_called is False
    
def test_main_continues_on_warnings(monkeypatch):
    sample_df = pd.DataFrame({
        "order_id": [1, 1],
        "quantity": [2, 2],
        "unit_price": [100, 100],
        "product": ["Laptop", "Laptop"],
        "region": ["Aswan", "Aswan"],
        "payment_method": ["Cash", "Cash"],
    })

    monkeypatch.setattr(main, "load_data", lambda _: sample_df)

    analysis_called = False

    def fake_analyze_sales(df):
        nonlocal analysis_called
        analysis_called = True
        return {
            "total_revenue": 400,
            "total_quantity_sold": 4,
            "total_orders": 1,
        }

    monkeypatch.setattr(main, "analyze_sales", fake_analyze_sales)

    monkeypatch.setattr(main, "plot_revenue_by_product", lambda _: None)
    monkeypatch.setattr(main, "plot_quantity_by_product", lambda _: None)
    monkeypatch.setattr(main, "plot_revenue_by_region", lambda _: None)
    monkeypatch.setattr(main, "plot_quantity_by_region", lambda _: None)
    monkeypatch.setattr(main, "plot_revenue_by_payment_method", lambda _: None)
    monkeypatch.setattr(main, "plot_orders_by_payment_method", lambda _: None)
    monkeypatch.setattr(main, "export_to_excel", lambda *_: None)

    main.main()

    assert analysis_called is True
    
def test_main_continues_on_clean_data(monkeypatch):
    sample_df = pd.DataFrame({
        "order_id": [1, 2],
        "quantity": [2, 3],
        "unit_price": [100, 200],
        "product": ["Laptop", "Mouse"],
        "region": ["Aswan", "Cairo"],
        "payment_method": ["Cash", "Card"],
    })

    monkeypatch.setattr(main, "load_data", lambda _: sample_df)

    analysis_called = False
    export_called = False

    def fake_analyze_sales(df):
        nonlocal analysis_called
        analysis_called = True
        return {
            "total_revenue": 800,
            "total_quantity_sold": 5,
            "total_orders": 2,
        }

    def fake_export_to_excel(results, path):
        nonlocal export_called
        export_called = True

    monkeypatch.setattr(main, "analyze_sales", fake_analyze_sales)
    monkeypatch.setattr(main, "export_to_excel", fake_export_to_excel)

    monkeypatch.setattr(main, "plot_revenue_by_product", lambda _: None)
    monkeypatch.setattr(main, "plot_quantity_by_product", lambda _: None)
    monkeypatch.setattr(main, "plot_revenue_by_region", lambda _: None)
    monkeypatch.setattr(main, "plot_quantity_by_region", lambda _: None)
    monkeypatch.setattr(main, "plot_revenue_by_payment_method", lambda _: None)
    monkeypatch.setattr(main, "plot_orders_by_payment_method", lambda _: None)

    main.main()

    assert analysis_called is True
    assert export_called is True

def test_main_handles_missing_file(monkeypatch, capsys):
    def raise_file_not_found(_):
        raise FileNotFoundError("File not found")

    monkeypatch.setattr(main, "load_data", raise_file_not_found)

    main.main()

    captured = capsys.readouterr()
    assert "Error loading data" in captured.out


def test_main_generates_all_six_charts(monkeypatch):
    sample_df = pd.DataFrame({
        "order_id": [1, 2],
        "quantity": [2, 3],
        "unit_price": [100, 200],
        "product": ["Laptop", "Mouse"],
        "region": ["Aswan", "Cairo"],
        "payment_method": ["Cash", "Card"],
    })

    monkeypatch.setattr(main, "load_data", lambda _: sample_df)
    monkeypatch.setattr(
        main,
        "analyze_sales",
        lambda _: {
            "total_revenue": 800,
            "total_quantity_sold": 5,
            "total_orders": 2,
        },
    )

    chart_calls = []

    chart_functions = [
        "plot_revenue_by_product",
        "plot_quantity_by_product",
        "plot_revenue_by_region",
        "plot_quantity_by_region",
        "plot_revenue_by_payment_method",
        "plot_orders_by_payment_method",
    ]

    for function_name in chart_functions:
        monkeypatch.setattr(
            main,
            function_name,
            lambda _, name=function_name: chart_calls.append(name),
        )

    monkeypatch.setattr(main, "export_to_excel", lambda *_: None)

    main.main()

    assert len(chart_calls) == 6
    assert set(chart_calls) == set(chart_functions)


def test_main_handles_export_failure(monkeypatch, capsys):
    sample_df = pd.DataFrame({
        "order_id": [1],
        "quantity": [2],
        "unit_price": [100],
        "product": ["Laptop"],
        "region": ["Aswan"],
        "payment_method": ["Cash"],
    })

    monkeypatch.setattr(main, "load_data", lambda _: sample_df)
    monkeypatch.setattr(
        main,
        "analyze_sales",
        lambda _: {
            "total_revenue": 200,
            "total_quantity_sold": 2,
            "total_orders": 1,
        },
    )

    chart_functions = [
        "plot_revenue_by_product",
        "plot_quantity_by_product",
        "plot_revenue_by_region",
        "plot_quantity_by_region",
        "plot_revenue_by_payment_method",
        "plot_orders_by_payment_method",
    ]

    for function_name in chart_functions:
        monkeypatch.setattr(main, function_name, lambda _: None)

    def raise_export_error(*_):
        raise OSError("Disk is full")

    monkeypatch.setattr(main, "export_to_excel", raise_export_error)

    main.main()

    captured = capsys.readouterr()
    assert "Error exporting report" in captured.out


def test_main_cleans_invalid_rows_and_continues(monkeypatch):
    sample_df = pd.DataFrame({
        "order_id": [1, 2, 3],
        "quantity": [2, -5, 3],
        "unit_price": [100, 200, None],
        "product": ["Laptop", "Mouse", "Keyboard"],
        "region": ["Cairo", "Aswan", "Giza"],
        "payment_method": ["Cash", "Card", "Wallet"],
    })

    monkeypatch.setattr(main, "load_data", lambda _: sample_df)

    received_df = None

    def capture_analyze(df):
        nonlocal received_df
        received_df = df.copy()
        return {
            "total_revenue": 200.0,
            "total_quantity_sold": 2.0,
            "total_orders": 1,
        }

    monkeypatch.setattr(main, "analyze_sales", capture_analyze)
    for fn in (
        "plot_revenue_by_product",
        "plot_quantity_by_product",
        "plot_revenue_by_region",
        "plot_quantity_by_region",
        "plot_revenue_by_payment_method",
        "plot_orders_by_payment_method",
    ):
        monkeypatch.setattr(main, fn, lambda _: None)
    monkeypatch.setattr(main, "export_to_excel", lambda *_: None)

    main.main()

    assert received_df is not None
    assert len(received_df) == 1
    assert received_df.loc[0, "order_id"] == 1
    assert "is_outlier" in received_df.columns


def test_main_stops_when_no_valid_rows_after_cleaning(monkeypatch, capsys):
    sample_df = pd.DataFrame({
        "order_id": [1, 2],
        "quantity": [-1, 0],
        "unit_price": [100, 200],
    })

    monkeypatch.setattr(main, "load_data", lambda _: sample_df)

    analysis_called = False

    def fake_analyze(_):
        nonlocal analysis_called
        analysis_called = True

    monkeypatch.setattr(main, "analyze_sales", fake_analyze)

    main.main()

    captured = capsys.readouterr()
    assert analysis_called is False
    assert "No valid rows remaining after cleaning" in captured.out
