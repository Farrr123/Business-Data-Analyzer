"""Phase 4B Interactive Data Quality & Statistical Cleaning Workspace."""

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from analyzer.config import (
    DEFAULT_DROP_DUPLICATES,
    DEFAULT_FILL_MISSING_PERIODS,
    DEFAULT_GROWTH_FREQ,
    DEFAULT_IQR_MULTIPLIER,
    DEFAULT_MAD_THRESHOLD,
    DEFAULT_MISSING_STRATEGY,
    DEFAULT_OUTLIER_ACTION,
    DEFAULT_OUTLIER_METHOD,
    DEFAULT_OUTLIER_MIN_SAMPLE_SIZE,
    DEFAULT_OUTLIER_MODE,
    DEFAULT_ZSCORE_THRESHOLD,
)
from analyzer.models import PipelineResult
from analyzer.ui.icons import nav_icon_size, svg_icon
from analyzer.ui.theme import apply_card_shadow, set_badge_style
from analyzer.ui.widgets import (
    KpiCard,
    NoScrollComboBox,
    NoScrollDoubleSpinBox,
    NoScrollSpinBox,
    StyledCheckBox,
)


class QualityPage(QWidget):
    """Interactive validation KPI summary, cleaning policy controls, and cleaning log."""

    run_requested = Signal()
    policy_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._suppress_signals = False
        self._build_ui()

    def _build_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea(self)
        scroll.setObjectName("pageScrollArea")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget(scroll)
        container.setObjectName("pageScrollContents")
        page_layout = QVBoxLayout(container)
        page_layout.setContentsMargins(24, 18, 24, 24)
        page_layout.setSpacing(16)

        # Page header
        header_box = QVBoxLayout()
        header_box.setSpacing(2)
        title_lbl = QLabel("Data Quality & Cleaning Policy", container)
        title_lbl.setProperty("role", "pageTitle")
        subtitle_lbl = QLabel(
            "Inspect pre-run validation diagnostics, configure missing-value "
            "and outlier safeguards, and review row-level cleaning actions.",
            container,
        )
        subtitle_lbl.setProperty("role", "pageSubtitle")
        subtitle_lbl.setWordWrap(True)
        header_box.addWidget(title_lbl)
        header_box.addWidget(subtitle_lbl)
        page_layout.addLayout(header_box)

        # Top row: 4 Validation Summary KPI cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)

        self.rows_card = KpiCard(
            "Total Rows",
            "—",
            "No dataset loaded",
            "neutral",
            container,
        )
        self.missing_card = KpiCard(
            "Missing & Corrupt Values",
            "—",
            "Awaiting file",
            "neutral",
            container,
        )
        self.duplicates_card = KpiCard(
            "Exact Duplicates",
            "—",
            "Multi-line orders preserved",
            "neutral",
            container,
        )
        self.returns_card = KpiCard(
            "Potential Returns (Neg Qty)",
            "—",
            "Quarantined separately",
            "neutral",
            container,
        )

        kpi_row.addWidget(self.rows_card)
        kpi_row.addWidget(self.missing_card)
        kpi_row.addWidget(self.duplicates_card)
        kpi_row.addWidget(self.returns_card)
        page_layout.addLayout(kpi_row)

        # Cleaning & Statistical Policy Card
        page_layout.addWidget(self._build_policy_card(container))

        # Cleaning Execution Log & Warnings Card
        page_layout.addWidget(self._build_log_card(container), stretch=1)

        scroll.setWidget(container)
        root_layout.addWidget(scroll)

    def _build_policy_card(self, parent: QWidget) -> QFrame:
        card = QFrame(parent)
        card.setProperty("card", True)
        apply_card_shadow(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        top_row = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("Cleaning & Statistical Safeguards", card)
        title.setProperty("role", "cardTitle")
        sub = QLabel(
            "Bound directly to the stateless analysis pipeline — raw files are never altered.",
            card,
        )
        sub.setProperty("role", "cardSubtitle")
        sub.setWordWrap(True)
        title_box.addWidget(title)
        title_box.addWidget(sub)

        self.apply_run_btn = QPushButton("Apply && Run Analysis", card)
        self.apply_run_btn.setObjectName("primaryCta")
        self.apply_run_btn.setIcon(svg_icon("play", color="#FFFFFF", size=13))
        self.apply_run_btn.setIconSize(nav_icon_size(13))
        self.apply_run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.apply_run_btn.setEnabled(False)
        self.apply_run_btn.clicked.connect(self.run_requested.emit)

        top_row.addLayout(title_box, stretch=1)
        top_row.addWidget(self.apply_run_btn)
        layout.addLayout(top_row)

        # 3-column grid of primary cleaning & time-series controls
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(10)

        self.missing_combo = NoScrollComboBox(card)
        self.missing_combo.addItem("Drop incomplete required rows", "drop")
        self.missing_combo.addItem(
            "Median imputation (per-product price)", "median"
        )
        self.missing_combo.addItem(
            "Mean imputation (per-product price)", "mean"
        )
        self._select_combo_data(self.missing_combo, DEFAULT_MISSING_STRATEGY)

        self.outlier_method_combo = NoScrollComboBox(card)
        self.outlier_method_combo.addItem("IQR — Interquartile Fence", "iqr")
        self.outlier_method_combo.addItem("MAD — Modified Z-Score", "mad")
        self.outlier_method_combo.addItem(
            "Z-Score — Standard Deviation", "zscore"
        )
        self._select_combo_data(self.outlier_method_combo, DEFAULT_OUTLIER_METHOD)

        self.outlier_action_combo = NoScrollComboBox(card)
        self.outlier_action_combo.addItem("Flag outlier rows only", "flag")
        self.outlier_action_combo.addItem("Cap values at fence bounds", "cap")
        self.outlier_action_combo.addItem("Remove outlier rows", "remove")
        self._select_combo_data(self.outlier_action_combo, DEFAULT_OUTLIER_ACTION)

        self.outlier_mode_combo = NoScrollComboBox(card)
        self.outlier_mode_combo.addItem("Global (entire column)", "global")
        self.outlier_mode_combo.addItem("Grouped (per category)", "grouped")
        self._select_combo_data(self.outlier_mode_combo, DEFAULT_OUTLIER_MODE)

        self.group_by_combo = NoScrollComboBox(card)
        self.group_by_combo.addItem("Product", "product")
        self.group_by_combo.addItem("Region", "region")
        self.group_by_combo.addItem("Payment Method", "payment_method")
        self.group_by_combo.setEnabled(
            self.outlier_mode_combo.currentData() == "grouped"
        )

        self.freq_combo = NoScrollComboBox(card)
        self.freq_combo.addItem("Auto-detect frequency", "auto")
        self.freq_combo.addItem("Daily (D)", "D")
        self.freq_combo.addItem("Weekly (W)", "W")
        self.freq_combo.addItem("Monthly (M)", "ME")
        self.freq_combo.addItem("Quarterly (Q)", "Q")
        self._select_combo_data(self.freq_combo, DEFAULT_GROWTH_FREQ)

        controls = (
            ("Missing Value Strategy", self.missing_combo, 0, 0),
            ("Outlier Detection Method", self.outlier_method_combo, 0, 1),
            ("Outlier Handling Action", self.outlier_action_combo, 0, 2),
            ("Outlier Detection Scope", self.outlier_mode_combo, 1, 0),
            ("Group By Column (Grouped Mode)", self.group_by_combo, 1, 1),
            ("Time-Series Growth Frequency", self.freq_combo, 1, 2),
        )
        for label_text, widget, r_idx, c_idx in controls:
            box = QVBoxLayout()
            box.setSpacing(4)
            lbl = QLabel(label_text, card)
            lbl.setStyleSheet(
                "font-size: 12px; font-weight: 600; background: transparent;"
            )
            box.addWidget(lbl)
            box.addWidget(widget)
            grid.addLayout(box, r_idx, c_idx)
            widget.currentIndexChanged.connect(self._on_control_changed)

        self.outlier_mode_combo.currentIndexChanged.connect(
            self._sync_group_by_enabled
        )

        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        layout.addLayout(grid)

        # Checkboxes row
        toggles_row = QHBoxLayout()
        toggles_row.setSpacing(24)
        self.drop_duplicates_cb = StyledCheckBox("Drop exact duplicate rows", card)
        self.drop_duplicates_cb.setChecked(DEFAULT_DROP_DUPLICATES)
        self.drop_duplicates_cb.toggled.connect(self._on_control_changed)

        self.fill_periods_cb = StyledCheckBox(
            "Fill missing calendar periods with zero-revenue continuity",
            card,
        )
        self.fill_periods_cb.setChecked(DEFAULT_FILL_MISSING_PERIODS)
        self.fill_periods_cb.toggled.connect(self._on_control_changed)

        toggles_row.addWidget(self.drop_duplicates_cb)
        toggles_row.addWidget(self.fill_periods_cb)
        toggles_row.addStretch()
        layout.addLayout(toggles_row)

        # Progressive Disclosure: Statistical Thresholds
        self.thresholds_toggle_btn = QPushButton(
            "Statistical Thresholds ▸", card
        )
        self.thresholds_toggle_btn.setObjectName("disclosureToggle")
        self.thresholds_toggle_btn.setCheckable(True)
        self.thresholds_toggle_btn.setChecked(False)
        self.thresholds_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.thresholds_toggle_btn.toggled.connect(self._on_thresholds_toggled)
        layout.addWidget(self.thresholds_toggle_btn)

        self.thresholds_panel = QWidget(card)
        self.thresholds_panel.setVisible(False)
        th_grid = QGridLayout(self.thresholds_panel)
        th_grid.setContentsMargins(2, 4, 2, 2)
        th_grid.setHorizontalSpacing(16)
        th_grid.setVerticalSpacing(6)

        self.iqr_spin = NoScrollDoubleSpinBox(self.thresholds_panel)
        self.iqr_spin.setRange(0.1, 10.0)
        self.iqr_spin.setSingleStep(0.1)
        self.iqr_spin.setDecimals(2)
        self.iqr_spin.setValue(DEFAULT_IQR_MULTIPLIER)
        self.iqr_spin.valueChanged.connect(self._on_control_changed)

        self.mad_spin = NoScrollDoubleSpinBox(self.thresholds_panel)
        self.mad_spin.setRange(0.5, 20.0)
        self.mad_spin.setSingleStep(0.5)
        self.mad_spin.setDecimals(2)
        self.mad_spin.setValue(DEFAULT_MAD_THRESHOLD)
        self.mad_spin.valueChanged.connect(self._on_control_changed)

        self.zscore_spin = NoScrollDoubleSpinBox(self.thresholds_panel)
        self.zscore_spin.setRange(0.5, 20.0)
        self.zscore_spin.setSingleStep(0.5)
        self.zscore_spin.setDecimals(2)
        self.zscore_spin.setValue(DEFAULT_ZSCORE_THRESHOLD)
        self.zscore_spin.valueChanged.connect(self._on_control_changed)

        self.min_sample_spin = NoScrollSpinBox(self.thresholds_panel)
        self.min_sample_spin.setRange(2, 500)
        self.min_sample_spin.setSingleStep(1)
        self.min_sample_spin.setValue(DEFAULT_OUTLIER_MIN_SAMPLE_SIZE)
        self.min_sample_spin.valueChanged.connect(self._on_control_changed)

        threshold_items = (
            ("IQR Fence Multiplier", self.iqr_spin, 0),
            ("MAD Modified Z Threshold", self.mad_spin, 1),
            ("Standard Z-Score Threshold", self.zscore_spin, 2),
            ("Min Group Sample Size", self.min_sample_spin, 3),
        )
        for lbl_text, spin_w, col_i in threshold_items:
            t_lbl = QLabel(lbl_text, self.thresholds_panel)
            t_lbl.setProperty("role", "cardSubtitle")
            th_grid.addWidget(t_lbl, 0, col_i)
            th_grid.addWidget(spin_w, 1, col_i)
            th_grid.setColumnStretch(col_i, 1)

        layout.addWidget(self.thresholds_panel)
        return card

    def _build_log_card(self, parent: QWidget) -> QFrame:
        card = QFrame(parent)
        card.setProperty("card", True)
        apply_card_shadow(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 16, 20, 18)
        layout.setSpacing(10)

        top_row = QHBoxLayout()
        title = QLabel("Cleaning Log & Quality Notices", card)
        title.setProperty("role", "cardTitle")

        self.log_status_badge = QLabel("Awaiting analysis run", card)
        set_badge_style(self.log_status_badge, "neutral")

        top_row.addWidget(title)
        top_row.addStretch()
        top_row.addWidget(self.log_status_badge)
        layout.addLayout(top_row)

        self.log_body_label = QLabel(
            "Run analysis to view detailed row retention, outlier safeguards, "
            "imputation notes, and negative-quantity return handling.",
            card,
        )
        self.log_body_label.setProperty("role", "pageSubtitle")
        self.log_body_label.setWordWrap(True)
        self.log_body_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        layout.addWidget(self.log_body_label)
        layout.addStretch()
        return card

    @staticmethod
    def _select_combo_data(combo: NoScrollComboBox, target_value: Any) -> None:
        idx = combo.findData(target_value)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def _sync_group_by_enabled(self) -> None:
        is_grouped = self.outlier_mode_combo.currentData() == "grouped"
        self.group_by_combo.setEnabled(is_grouped)

    def _on_thresholds_toggled(self, expanded: bool) -> None:
        self.thresholds_panel.setVisible(expanded)
        arrow = "▾" if expanded else "▸"
        self.thresholds_toggle_btn.setText(f"Statistical Thresholds {arrow}")

    def _on_control_changed(self) -> None:
        if self._suppress_signals:
            return
        self.policy_changed.emit()

    def set_run_enabled(self, enabled: bool) -> None:
        """Sync the ``Apply & Run Analysis`` button with dataset readiness."""
        self.apply_run_btn.setEnabled(enabled)

    def get_cleaning_overrides(self) -> dict[str, Any]:
        """Extract cleaning and time-series parameters for ``AnalysisConfig``."""
        mode = str(self.outlier_mode_combo.currentData() or DEFAULT_OUTLIER_MODE)
        group_by = (
            str(self.group_by_combo.currentData()) if mode == "grouped" else None
        )
        return {
            "missing_strategy": str(
                self.missing_combo.currentData() or DEFAULT_MISSING_STRATEGY
            ),
            "outlier_method": str(
                self.outlier_method_combo.currentData() or DEFAULT_OUTLIER_METHOD
            ),
            "outlier_action": str(
                self.outlier_action_combo.currentData() or DEFAULT_OUTLIER_ACTION
            ),
            "outlier_mode": mode,
            "outlier_group_by": group_by,
            "outlier_min_sample_size": int(self.min_sample_spin.value()),
            "iqr_multiplier": float(self.iqr_spin.value()),
            "mad_threshold": float(self.mad_spin.value()),
            "zscore_threshold": float(self.zscore_spin.value()),
            "drop_duplicates": bool(self.drop_duplicates_cb.isChecked()),
            "growth_freq": str(
                self.freq_combo.currentData() or DEFAULT_GROWTH_FREQ
            ),
            "fill_missing_periods": bool(self.fill_periods_cb.isChecked()),
        }

    def apply_saved_defaults(self, prefs: dict[str, Any]) -> None:
        """Restore lightweight cleaning preferences without firing invalidation."""
        self._suppress_signals = True
        try:
            if "missing_strategy" in prefs:
                self._select_combo_data(
                    self.missing_combo, prefs["missing_strategy"]
                )
            if "outlier_method" in prefs:
                self._select_combo_data(
                    self.outlier_method_combo, prefs["outlier_method"]
                )
            if "outlier_action" in prefs:
                self._select_combo_data(
                    self.outlier_action_combo, prefs["outlier_action"]
                )
            if "outlier_mode" in prefs:
                self._select_combo_data(
                    self.outlier_mode_combo, prefs["outlier_mode"]
                )
            if "growth_freq" in prefs:
                self._select_combo_data(self.freq_combo, prefs["growth_freq"])
            self._sync_group_by_enabled()
        finally:
            self._suppress_signals = False

    def update_pre_analysis_quality(self, quality_report: dict | None) -> None:
        """Populate the 4 top KPI cards from live pre-run validation."""
        if quality_report is None:
            self.rows_card.update_card(
                "—", badge_text="No dataset loaded", badge_variant="neutral"
            )
            self.missing_card.update_card(
                "—", badge_text="Awaiting file", badge_variant="neutral"
            )
            self.duplicates_card.update_card(
                "—",
                badge_text="Multi-line orders preserved",
                badge_variant="neutral",
            )
            self.returns_card.update_card(
                "—",
                badge_text="Quarantined separately",
                badge_variant="neutral",
            )
            return

        self._render_quality_kpis(quality_report, cleaning_report=None)
        set_badge_style(self.log_status_badge, "info", "Pre-run check ready")
        self.log_body_label.setText(
            "Pre-analysis validation complete. Review cleaning safeguards above "
            "and click 'Apply & Run Analysis' to execute the full pipeline."
        )

    def clear_post_run_results(
        self,
        pre_quality_report: dict | None = None,
    ) -> None:
        """Invalidate post-run cleaning logs so stale results never remain visible."""
        self.update_pre_analysis_quality(pre_quality_report)
        if pre_quality_report is None:
            set_badge_style(
                self.log_status_badge, "neutral", "Awaiting analysis run"
            )
            self.log_body_label.setText(
                "Run analysis to view detailed row retention, outlier safeguards, "
                "imputation notes, and negative-quantity return handling."
            )

    def _render_quality_kpis(
        self,
        quality_report: dict,
        cleaning_report: dict | None,
    ) -> None:
        total_rows = int(quality_report.get("total_rows", 0))
        total_cols = int(quality_report.get("total_columns", 0))

        if cleaning_report is not None:
            final_rows = int(cleaning_report.get("final_rows", 0))
            removed = int(cleaning_report.get("rows_removed", 0))
            self.rows_card.update_card(
                f"{total_rows:,}",
                badge_text=f"{final_rows:,} valid · {removed:,} removed",
                badge_variant="success" if removed == 0 else "warning",
            )
        else:
            self.rows_card.update_card(
                f"{total_rows:,}",
                badge_text=f"{total_cols} columns · Pre-run",
                badge_variant="info",
            )

        missing_map = quality_report.get("missing_values", {}) or {}
        total_missing = int(sum(int(v) for v in missing_map.values()))
        total_corrupt = (
            int(quality_report.get("invalid_quantity", 0))
            + int(quality_report.get("invalid_unit_price", 0))
            + int(quality_report.get("invalid_unit_cost", 0))
            + int(quality_report.get("invalid_cost", 0))
            + int(quality_report.get("invalid_dates", 0))
        )
        crit = quality_report.get("critical_issues", {}) or {}
        has_crit = bool(
            crit.get("missing_required_columns")
            or crit.get("missing_required_values")
            or crit.get("invalid_quantity", 0) > 0
            or crit.get("invalid_unit_price", 0) > 0
        )
        miss_variant = (
            "success"
            if (total_missing + total_corrupt) == 0
            else ("error" if has_crit else "warning")
        )
        self.missing_card.update_card(
            f"{total_missing + total_corrupt:,}",
            badge_text=f"{total_missing} missing · {total_corrupt} corrupt",
            badge_variant=miss_variant,
        )

        exact_dups = int(
            quality_report.get(
                "exact_duplicate_rows",
                quality_report.get("duplicate_rows", 0),
            )
        )
        multi_line = int(quality_report.get("multi_line_order_ids", 0))
        self.duplicates_card.update_card(
            f"{exact_dups:,}",
            badge_text=f"{exact_dups} exact · {multi_line} multi-line orders",
            badge_variant="success" if exact_dups == 0 else "warning",
        )

        pot_returns = int(
            cleaning_report.get("potential_returns_count", 0)
            if cleaning_report is not None
            else quality_report.get("potential_returns", 0)
        )
        self.returns_card.update_card(
            f"{pot_returns:,}",
            badge_text=(
                "Quarantined as returns" if pot_returns > 0 else "0 detected"
            ),
            badge_variant="warning" if pot_returns > 0 else "success",
        )

    def update_from_result(self, result: PipelineResult) -> None:
        """Render post-run KPIs and structured cleaning log from ``PipelineResult``."""
        q_rep = result.quality_report
        c_rep = result.cleaning_report
        self._render_quality_kpis(q_rep, cleaning_report=c_rep)

        if result.status != "success" or c_rep is None:
            set_badge_style(self.log_status_badge, "error", "Pipeline stopped")
            lines = [f"• Pipeline status: {result.status}"]
            for warn in result.warnings:
                lines.append(f"• {warn}")
            self.log_body_label.setText("\n".join(lines))
            return

        set_badge_style(self.log_status_badge, "success", "Cleaning completed")

        bullets: list[str] = [
            f"• Rows retained: {c_rep['final_rows']:,} of {c_rep['initial_rows']:,} "
            f"({c_rep['rows_removed']:,} removed; missing strategy: "
            f"{c_rep['missing_strategy']})."
        ]

        if c_rep.get("duplicates_removed", 0) > 0:
            bullets.append(
                f"• Exact duplicates removed: {c_rep['duplicates_removed']:,}."
            )

        imputed = {
            k: v for k, v in (c_rep.get("imputed_values") or {}).items() if v > 0
        }
        if imputed:
            imp_summary = ", ".join(f"{k}: {v}" for k, v in imputed.items())
            bullets.append(f"• Imputed missing values: {imp_summary}.")

        method_upper = str(c_rep.get("outlier_method", "iqr")).upper()
        mode_str = str(c_rep.get("outlier_mode", "global"))
        action_str = str(c_rep.get("outlier_action", "flag"))
        total_out = int(c_rep.get("total_outlier_rows", 0))
        bullets.append(
            f"• Outliers ({method_upper}, {mode_str}, action='{action_str}'): "
            f"{total_out:,} row(s) flagged/handled."
        )

        skip_reasons = c_rep.get("outlier_skip_reasons") or {}
        if skip_reasons:
            reasons_str = ", ".join(
                f"{reason}: {cnt}" for reason, cnt in skip_reasons.items()
            )
            bullets.append(
                f"• Statistical safeguard skips ({reasons_str}) — constant or "
                "small groups safely skipped."
            )

        if c_rep.get("potential_returns_warning"):
            bullets.append(f"• {c_rep['potential_returns_warning']}")

        for imp_warn in c_rep.get("imputation_warnings") or []:
            bullets.append(f"• {imp_warn}")

        self.log_body_label.setText("\n".join(bullets))
