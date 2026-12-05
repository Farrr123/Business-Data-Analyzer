"""Basic project setup and public API smoke tests."""


def test_analyzer_package_imports_and_public_exports():
    import analyzer

    expected_exports = {
        "AnalysisConfig",
        "PipelineResult",
        "run_pipeline",
        "load_data",
        "validate_data",
        "clean_data",
        "analyze_sales",
        "export_to_excel",
        "__version__",
    }

    assert set(analyzer.__all__) == expected_exports
    for symbol in expected_exports:
        assert hasattr(analyzer, symbol)
        assert getattr(analyzer, symbol) is not None
