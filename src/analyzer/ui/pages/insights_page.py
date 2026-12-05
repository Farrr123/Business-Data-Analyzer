"""Phase 4B Executive Insights, Embedded Matplotlib Charts & Filterable Breakdowns."""

import pandas as pd
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.ticker import StrMethodFormatter
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from analyzer.models import PipelineResult
from analyzer.ui.icons import svg_pixmap
from analyzer.ui.table_model import PandasTableModel
from analyzer.ui.theme import (
    ACCENT_BLUE,
    BADGE_SUCCESS_FG,
    BADGE_WARNING_FG,
    CARD_BG,
    PRIMARY_NAVY,
    TEXT_MUTED,
    TEXT_SECONDARY,
    apply_card_shadow,
    polish_widget,
    set_badge_style,
)
from analyzer.ui.widgets import (
    AbcBadgeDelegate,
    KpiCard,
    SearchableTableCard,
    SegmentedControl,
    configure_white_table_viewport,
)


def classify_abc_pareto(prev_cumulative_share: float) -> str:
    """Assign Pareto ABC class using cumulative share prior to the current item."""
    if prev_cumulative_share < 0.80 - 1e-9:
        return "A"
    if prev_cumulative_share < 0.95 - 1e-9:
        return "B"
    return "C"


def _shorten_label(label: str, max_len: int = 20) -> str:
    text = str(label).strip()
    if len(text) <= max_len:
        return text
    return f"{text[: max_len - 1]}…"


def build_product_abc_dataframe(
    by_product: pd.DataFrame,
    currency: str,
) -> pd.DataFrame:
    """Construct a presentation-ready By Product DataFrame with ABC classes."""
    if by_product is None or by_product.empty:
        return pd.DataFrame()

    sorted_df = by_product.sort_values("total_revenue", ascending=False)
    total_rev = float(sorted_df["total_revenue"].sum())
    has_profit = "known_profit" in sorted_df.columns

    rows: list[dict] = []
    cumulative = 0.0
    for product_name, r in sorted_df.iterrows():
        rev = float(r["total_revenue"])
        qty = float(r["total_quantity_sold"])
        share_pct = ((rev / total_rev) * 100.0) if total_rev != 0.0 else 0.0
        abc = classify_abc_pareto(cumulative)
        cumulative += (rev / total_rev) if total_rev != 0.0 else 0.0

        item: dict = {
            "Product": str(product_name),
            "Quantity Sold": int(qty) if qty.is_integer() else qty,
            f"Total Revenue ({currency})": rev,
            "Revenue Share (%)": share_pct,
            "ABC Class": abc,
        }
        if has_profit:
            kp = r["known_profit"]
            km = r["known_profit_margin_pct"]
            item[f"Known Profit ({currency})"] = (
                "N/A" if pd.isna(kp) else float(kp)
            )
            item["Known Margin (%)"] = "N/A" if pd.isna(km) else float(km)
        rows.append(item)

    return pd.DataFrame(rows)


class InsightsPage(QWidget):
    """Executive KPIs, segmented control switcher, embedded charts, and tables."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._result: PipelineResult | None = None
        self._currency: str = "EGP"
        self._current_chart_idx: int = 0
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.mode_stack = QStackedWidget(self)
        self.mode_stack.addWidget(self._build_empty_state())
        self.mode_stack.addWidget(self._build_populated_view())

        outer.addWidget(self.mode_stack)
        self.mode_stack.setCurrentIndex(0)

    def _build_empty_state(self) -> QWidget:
        wrapper = QWidget(self)
        wrapper.setObjectName("pageScrollContents")
        layout = QVBoxLayout(wrapper)
        layout.setContentsMargins(28, 28, 28, 28)

        card = QFrame(wrapper)
        card.setProperty("card", True)
        apply_card_shadow(card)

        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(36, 42, 36, 42)
        c_layout.setSpacing(10)
        c_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_lbl = QLabel(card)
        icon_lbl.setPixmap(svg_pixmap("pie-chart", color=ACCENT_BLUE, size=32))
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel("No Active Analysis Insights", card)
        title.setProperty("role", "pageTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        sub = QLabel(
            "Load a dataset in Import & Map and click 'Run Analysis' to populate "
            "executive KPI cards, embedded charts, and Pareto ABC breakdowns.",
            card,
        )
        sub.setProperty("role", "pageSubtitle")
        sub.setWordWrap(True)
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setMaximumWidth(520)

        c_layout.addWidget(icon_lbl)
        c_layout.addWidget(title)
        c_layout.addWidget(sub)

        layout.addStretch()
        layout.addWidget(card)
        layout.addStretch()
        return wrapper

    def _build_populated_view(self) -> QWidget:
        scroll = QScrollArea(self)
        scroll.setObjectName("pageScrollArea")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget(scroll)
        container.setObjectName("pageScrollContents")
        page_layout = QVBoxLayout(container)
        page_layout.setContentsMargins(24, 18, 24, 24)
        page_layout.setSpacing(14)

        # Top KPI row (4 floating white cards)
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        self.rev_card = KpiCard("Total Revenue", "—", "", "success", container)
        self.cost_card = KpiCard("Known Cost", "—", "", "neutral", container)
        self.profit_card = KpiCard("Known Profit", "—", "", "info", container)
        self.margin_card = KpiCard(
            "Known Profit Margin", "—", "", "neutral", container
        )
        kpi_row.addWidget(self.rev_card)
        kpi_row.addWidget(self.cost_card)
        kpi_row.addWidget(self.profit_card)
        kpi_row.addWidget(self.margin_card)
        page_layout.addLayout(kpi_row)

        # Secondary compact operational strip (AOV, Orders, Quantity, Unlinked Rev)
        self.secondary_strip = QFrame(container)
        self.secondary_strip.setProperty("card", True)
        apply_card_shadow(self.secondary_strip, blur_radius=12.0, y_offset=2.0, alpha=12)
        sec_row = QHBoxLayout(self.secondary_strip)
        sec_row.setContentsMargins(18, 10, 18, 10)
        sec_row.setSpacing(16)

        self.aov_pill = QLabel("AOV: —", self.secondary_strip)
        set_badge_style(self.aov_pill, "info")
        self.orders_pill = QLabel("Orders: —", self.secondary_strip)
        set_badge_style(self.orders_pill, "neutral")
        self.qty_pill = QLabel("Units Sold: —", self.secondary_strip)
        set_badge_style(self.qty_pill, "neutral")
        self.growth_pill = QLabel("Period Growth: —", self.secondary_strip)
        set_badge_style(self.growth_pill, "neutral")
        self.unlinked_pill = QLabel("", self.secondary_strip)
        set_badge_style(self.unlinked_pill, "warning")
        self.unlinked_pill.hide()

        sec_row.addWidget(self.aov_pill)
        sec_row.addWidget(self.orders_pill)
        sec_row.addWidget(self.qty_pill)
        sec_row.addWidget(self.growth_pill)
        sec_row.addWidget(self.unlinked_pill)
        sec_row.addStretch()
        page_layout.addWidget(self.secondary_strip)

        # Cost Coverage Status Banner
        self.coverage_banner = QFrame(container)
        self.coverage_banner.setProperty("banner", "success")
        cov_row = QHBoxLayout(self.coverage_banner)
        cov_row.setContentsMargins(14, 9, 14, 9)
        cov_row.setSpacing(10)
        self.coverage_icon = QLabel(self.coverage_banner)
        self.coverage_icon.setFixedSize(18, 18)
        self.coverage_label = QLabel("", self.coverage_banner)
        self.coverage_label.setWordWrap(True)
        self.coverage_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        cov_row.addWidget(self.coverage_icon)
        cov_row.addWidget(self.coverage_label, stretch=1)
        page_layout.addWidget(self.coverage_banner)

        # Segmented Control Pill Bar
        seg_row = QHBoxLayout()
        self.segmented_bar = SegmentedControl(
            (
                "Overview",
                "Products (ABC)",
                "Regions",
                "Payments",
                "Financials",
                "Returns",
            ),
            container,
        )
        self.segmented_bar.segment_changed.connect(
            lambda idx, _lbl: self._switch_insights_tab(idx)
        )
        seg_row.addWidget(self.segmented_bar)
        seg_row.addStretch()
        page_layout.addLayout(seg_row)

        # Stacked sub-workspaces
        self.tab_stack = QStackedWidget(container)
        self.tab_stack.addWidget(self._build_overview_tab(self.tab_stack))
        self.products_table_card = SearchableTableCard(
            "Sales Performance by Product (Pareto ABC)",
            subtitle="A: top 80% cumulative revenue · B: next 15% · C: remaining 5%",
            min_table_height=300,
            parent=self.tab_stack,
        )
        self.tab_stack.addWidget(self.products_table_card)

        self.regions_table_card = SearchableTableCard(
            "Regional Sales Breakdown",
            subtitle="Revenue distribution and unit volume across regions",
            min_table_height=300,
            parent=self.tab_stack,
        )
        self.tab_stack.addWidget(self.regions_table_card)

        self.payments_table_card = SearchableTableCard(
            "Payment Channel Breakdown",
            subtitle="Order count, volume, and revenue share by payment method",
            min_table_height=300,
            parent=self.tab_stack,
        )
        self.tab_stack.addWidget(self.payments_table_card)

        self.tab_stack.addWidget(self._build_financials_tab(self.tab_stack))
        self.tab_stack.addWidget(self._build_returns_tab(self.tab_stack))
        self._switch_insights_tab(0)

        page_layout.addWidget(self.tab_stack, stretch=1)
        scroll.setWidget(container)
        return scroll

    def _build_overview_tab(self, parent: QWidget) -> QWidget:
        tab = QWidget(parent)
        row = QHBoxLayout(tab)
        row.setContentsMargins(0, 2, 0, 0)
        row.setSpacing(16)

        # Left Floating Card: Embedded Matplotlib Chart + Switcher
        chart_card = QFrame(tab)
        chart_card.setProperty("card", True)
        apply_card_shadow(chart_card)
        c_layout = QVBoxLayout(chart_card)
        c_layout.setContentsMargins(18, 16, 18, 16)
        c_layout.setSpacing(10)

        c_top = QHBoxLayout()
        self.chart_card_title = QLabel("Revenue Breakdown", chart_card)
        self.chart_card_title.setProperty("role", "cardTitle")

        self.chart_switcher = SegmentedControl(
            ("Products", "Regions", "Trend", "Payments"),
            chart_card,
        )
        self.chart_switcher.segment_changed.connect(self._on_chart_switched)

        c_top.addWidget(self.chart_card_title)
        c_top.addStretch()
        c_top.addWidget(
            self.chart_switcher,
            alignment=Qt.AlignmentFlag.AlignVCenter,
        )
        c_layout.addLayout(c_top)

        self.figure = Figure(figsize=(5.8, 3.6), dpi=100, facecolor=CARD_BG)
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumHeight(290)
        self.canvas.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        c_layout.addWidget(self.canvas, stretch=1)

        # Right Floating Card: Deterministic Executive Insights + Top ABC Products
        right_card = QFrame(tab)
        right_card.setProperty("card", True)
        apply_card_shadow(right_card)
        r_layout = QVBoxLayout(right_card)
        r_layout.setContentsMargins(18, 14, 18, 14)
        r_layout.setSpacing(6)

        ins_title = QLabel("Executive Insights", right_card)
        ins_title.setProperty("role", "cardTitle")
        ins_title.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed
        )
        r_layout.addWidget(ins_title)

        self.insights_container = QVBoxLayout()
        self.insights_container.setSpacing(5)
        self.insight_labels: list[QLabel] = []
        for _ in range(4):
            lbl = QLabel("", right_card)
            lbl.setWordWrap(True)
            lbl.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed,
            )
            lbl.setStyleSheet(
                "background-color: #F8FAFC; border: 1px solid #E8EEF5; "
                "border-radius: 8px; padding: 6px 10px; font-size: 12px;"
            )
            self.insight_labels.append(lbl)
            self.insights_container.addWidget(lbl)
        r_layout.addLayout(self.insights_container)

        r_layout.addSpacing(4)
        abc_hdr = QLabel("TOP PRODUCTS (PARETO ABC)", right_card)
        abc_hdr.setProperty("role", "sectionLabel")
        abc_hdr.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed
        )
        r_layout.addWidget(abc_hdr)

        self.top_abc_model = PandasTableModel(parent=right_card)
        self.top_abc_table = QTableView(right_card)
        configure_white_table_viewport(self.top_abc_table)
        self.top_abc_table.setModel(self.top_abc_model)
        self.top_abc_table.setAlternatingRowColors(True)
        self.top_abc_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.top_abc_table.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection
        )
        self.top_abc_table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.top_abc_table.verticalHeader().setVisible(False)
        self.top_abc_table.verticalHeader().setDefaultSectionSize(27)
        self.top_abc_table.setFixedHeight(178)
        self._overview_abc_delegate = AbcBadgeDelegate(self.top_abc_table)
        r_layout.addWidget(self.top_abc_table)
        r_layout.addStretch()

        row.addWidget(chart_card, stretch=3)
        row.addWidget(right_card, stretch=2)
        return tab

    def _build_financials_tab(self, parent: QWidget) -> QWidget:
        tab = QWidget(parent)
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(14)

        self.period_growth_card = SearchableTableCard(
            "Period-over-Period Growth",
            subtitle=(
                "Positive growth in emerald, negative in red, "
                "partial/missing cost periods marked N/A"
            ),
            min_table_height=210,
            parent=tab,
        )
        self.product_profit_card = SearchableTableCard(
            "Product Profitability (Known-Cost Basis)",
            subtitle="Margins and profit computed strictly on records with valid known costs",
            min_table_height=220,
            parent=tab,
        )
        layout.addWidget(self.period_growth_card)
        layout.addWidget(self.product_profit_card)
        return tab

    def _build_returns_tab(self, parent: QWidget) -> QWidget:
        tab = QWidget(parent)
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 2, 0, 0)

        self.returns_stack = QStackedWidget(tab)

        empty_card = QFrame(self.returns_stack)
        empty_card.setProperty("card", True)
        apply_card_shadow(empty_card)
        e_layout = QVBoxLayout(empty_card)
        e_layout.setContentsMargins(32, 42, 32, 42)
        e_layout.setSpacing(8)
        e_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        ok_icon = QLabel(empty_card)
        ok_icon.setPixmap(
            svg_pixmap("check-circle", color=BADGE_SUCCESS_FG, size=28)
        )
        ok_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ok_title = QLabel(
            "No Negative-Quantity Returns Detected", empty_card
        )
        ok_title.setProperty("role", "cardTitle")
        ok_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ok_sub = QLabel(
            "All valid sales records in this dataset had strictly positive quantities.",
            empty_card,
        )
        ok_sub.setProperty("role", "cardSubtitle")
        ok_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        e_layout.addWidget(ok_icon)
        e_layout.addWidget(ok_title)
        e_layout.addWidget(ok_sub)

        self.returns_table_card = SearchableTableCard(
            "Quarantined Potential Returns (Negative Quantity)",
            subtitle="Preserved separately for audit so gross sales KPIs are never distorted",
            min_table_height=300,
            parent=self.returns_stack,
        )

        self.returns_stack.addWidget(empty_card)
        self.returns_stack.addWidget(self.returns_table_card)
        layout.addWidget(self.returns_stack)
        return tab

    def _switch_insights_tab(self, index: int) -> None:
        """Size QStackedWidget dynamically to the active tab so Overview never over-stretches."""
        for i in range(self.tab_stack.count()):
            w = self.tab_stack.widget(i)
            if w is not None:
                v_pol = (
                    QSizePolicy.Policy.Preferred
                    if i == index
                    else QSizePolicy.Policy.Ignored
                )
                w.setSizePolicy(QSizePolicy.Policy.Expanding, v_pol)
        self.tab_stack.setCurrentIndex(index)
        self.tab_stack.adjustSize()

    def clear_results(self) -> None:
        """Immediately clear stale metrics, tables, and charts."""
        self._result = None
        self.figure.clear()
        self.canvas.draw_idle()
        self.mode_stack.setCurrentIndex(0)

    def set_currency(self, currency: str) -> None:
        """Re-render active insights when the user changes currency symbol."""
        self._currency = currency
        if self._result is not None and self._result.status == "success":
            self.update_from_result(self._result, currency=currency)

    def update_from_result(
        self,
        result: PipelineResult,
        *,
        currency: str = "EGP",
    ) -> None:
        """Populate all KPI cards, charts, insights, and filterable breakdown tables."""
        if result.status != "success" or result.analysis_results is None:
            self.clear_results()
            return

        self._result = result
        self._currency = currency
        res = result.analysis_results
        kpis = res.get("financial_kpis") or {}

        total_rev = float(res.get("total_revenue", 0.0))
        valid_rows = (
            len(result.cleaned_df) if result.cleaned_df is not None else 0
        )
        has_cost_col = bool(res.get("has_cost_column", False))
        has_cost_data = bool(res.get("has_cost_data", False))
        is_partial = bool(res.get("is_partial_cost_data", False))
        rec_cov = float(res.get("record_coverage_pct", 0.0))
        rev_cov = float(res.get("revenue_coverage_pct", 0.0))

        known_cost = res.get("known_cost")
        known_profit = res.get("known_profit")
        known_margin = res.get("known_profit_margin_pct")

        # 1. Top 4 KPI cards (NEVER render 0.00 when cost is unavailable)
        self.rev_card.update_card(
            f"{total_rev:,.2f} {currency}",
            badge_text=f"{valid_rows:,} valid records",
            badge_variant="success",
        )
        self.cost_card.update_card(
            f"{float(known_cost):,.2f} {currency}"
            if known_cost is not None
            else "N/A",
            badge_text=(
                f"{rec_cov:.1f}% record coverage"
                if has_cost_col
                else "No cost column"
            ),
            badge_variant="success"
            if (has_cost_data and not is_partial)
            else ("warning" if has_cost_col else "neutral"),
        )
        self.profit_card.update_card(
            f"{float(known_profit):,.2f} {currency}"
            if known_profit is not None
            else "N/A",
            badge_text=(
                "Known-cost basis"
                if known_profit is not None
                else "Cost unavailable"
            ),
            badge_variant="info" if known_profit is not None else "neutral",
        )
        self.margin_card.update_card(
            f"{float(known_margin):.2f}%"
            if known_margin is not None
            else "N/A",
            badge_text=(
                "Complete coverage"
                if (has_cost_data and not is_partial)
                else ("Partial coverage" if is_partial else "Unavailable")
            ),
            badge_variant=(
                "success"
                if (has_cost_data and not is_partial)
                else ("warning" if is_partial else "neutral")
            ),
        )

        # 2. Secondary operational strip
        aov = res.get("average_order_value")
        aov_str = (
            f"AOV: {float(aov):,.2f} {currency}" if aov is not None else "AOV: N/A"
        )
        set_badge_style(self.aov_pill, "info", aov_str)

        total_orders = int(res.get("total_orders", 0))
        set_badge_style(self.orders_pill, "neutral", f"Orders: {total_orders:,}")

        qty_sold = float(res.get("total_quantity_sold", 0.0))
        set_badge_style(self.qty_pill, "neutral", f"Quantity Sold: {qty_sold:,.0f}")

        growth = res.get("growth_rates") or {}
        overall_g = growth.get("overall_revenue_growth_pct")
        if overall_g is not None and pd.notna(overall_g):
            g_val = float(overall_g)
            g_variant = (
                "success" if g_val > 0 else ("error" if g_val < 0 else "neutral")
            )
            set_badge_style(
                self.growth_pill,
                g_variant,
                f"Overall Growth: {g_val:+.2f}%",
            )
        else:
            set_badge_style(self.growth_pill, "neutral", "Overall Growth: N/A")

        unlinked = float(res.get("unlinked_revenue", 0.0))
        if unlinked > 0.0:
            set_badge_style(
                self.unlinked_pill,
                "warning",
                f"Unlinked Revenue: {unlinked:,.2f} {currency}",
            )
            self.unlinked_pill.show()
        else:
            self.unlinked_pill.hide()

        # 3. Cost Coverage Banner
        if has_cost_col and has_cost_data and not is_partial:
            self.coverage_banner.setProperty("banner", "success")
            polish_widget(self.coverage_banner)
            self.coverage_icon.setPixmap(
                svg_pixmap("check-circle", color=BADGE_SUCCESS_FG, size=16)
            )
            self.coverage_label.setStyleSheet(
                f"color: {BADGE_SUCCESS_FG}; font-size: 12px; "
                "font-weight: 600; background: transparent;"
            )
            self.coverage_label.setText(
                f"Complete Cost Coverage — {rec_cov:.1f}% of records and "
                f"{rev_cov:.1f}% of revenue include valid known costs."
            )
        else:
            self.coverage_banner.setProperty("banner", "warning")
            polish_widget(self.coverage_banner)
            self.coverage_icon.setPixmap(
                svg_pixmap("alert-triangle", color=BADGE_WARNING_FG, size=16)
            )
            self.coverage_label.setStyleSheet(
                f"color: {BADGE_WARNING_FG}; font-size: 12px; "
                "font-weight: 600; background: transparent;"
            )
            if has_cost_col:
                missing_c = int(kpis.get("missing_cost_records", 0))
                invalid_c = int(kpis.get("invalid_cost_records", 0))
                self.coverage_label.setText(
                    f"Partial / Missing Cost Coverage — Record Coverage: {rec_cov:.1f}% · "
                    f"Revenue Coverage: {rev_cov:.1f}% ({missing_c} missing, {invalid_c} invalid). "
                    "Profitability reflects known-cost records only."
                )
            else:
                self.coverage_label.setText(
                    "No unit_cost column mapped — Cost, Profit, and Margin KPIs are N/A "
                    "(Record Coverage: 0.0% · Revenue Coverage: 0.0%)."
                )

        # 4. Executive Insights + Top ABC Summary
        self._populate_executive_insights(res, currency)
        self._populate_breakdown_tables(result, currency)
        self._render_active_chart()

        self.mode_stack.setCurrentIndex(1)

    def _populate_executive_insights(self, res: dict, currency: str) -> None:
        bullets: list[str] = []
        total_rev = float(res.get("total_revenue", 0.0))

        by_prod = res.get("by_product")
        if isinstance(by_prod, pd.DataFrame) and not by_prod.empty:
            top_p = str(by_prod["total_revenue"].idxmax())
            top_p_rev = float(by_prod.loc[top_p, "total_revenue"])
            share = (top_p_rev / total_rev * 100.0) if total_rev else 0.0
            bullets.append(
                f"Top Revenue Product: {top_p} — {top_p_rev:,.2f} {currency} ({share:.1f}% share)"
            )

            vol_p = str(by_prod["total_quantity_sold"].idxmax())
            vol_q = float(by_prod.loc[vol_p, "total_quantity_sold"])
            bullets.append(
                f"Highest Volume SKU: {vol_p} — {vol_q:,.0f} units sold"
            )

        by_reg = res.get("by_region")
        if isinstance(by_reg, pd.DataFrame) and not by_reg.empty:
            top_r = str(by_reg["total_revenue"].idxmax())
            top_r_rev = float(by_reg.loc[top_r, "total_revenue"])
            r_share = (top_r_rev / total_rev * 100.0) if total_rev else 0.0
            bullets.append(
                f"Leading Region: {top_r} — {top_r_rev:,.2f} {currency} ({r_share:.1f}% share)"
            )

        km = res.get("known_profit_margin_pct")
        kp = res.get("known_profit")
        is_partial = bool(res.get("is_partial_cost_data", False))
        rev_cov = float(res.get("revenue_coverage_pct", 0.0))
        if km is not None and kp is not None:
            if is_partial:
                bullets.append(
                    f"Known Profit Margin: {float(km):.2f}% ({float(kp):,.2f} {currency}; "
                    f"partial {rev_cov:.1f}% revenue coverage)"
                )
            else:
                bullets.append(
                    f"Known Profit Margin: {float(km):.2f}% ({float(kp):,.2f} {currency}, "
                    "100.0% cost coverage)"
                )
        else:
            bullets.append(
                "Profitability: N/A — provide valid unit_cost values to compute margins"
            )

        for idx, lbl in enumerate(self.insight_labels):
            if idx < len(bullets):
                lbl.setText(bullets[idx])
                lbl.show()
            else:
                lbl.hide()

    def _populate_breakdown_tables(
        self,
        result: PipelineResult,
        currency: str,
    ) -> None:
        res = result.analysis_results or {}

        # Products ABC table + compact top-5 Overview table
        by_product = res.get("by_product")
        prod_abc_df = build_product_abc_dataframe(by_product, currency)
        pct_cols_prod = {"Revenue Share (%)", "Known Margin (%)"}
        self.products_table_card.set_dataframe(
            prod_abc_df,
            percent_columns=pct_cols_prod,
            abc_column_name="ABC Class",
        )

        if not prod_abc_df.empty:
            top5 = (
                prod_abc_df[
                    [
                        "Product",
                        f"Total Revenue ({currency})",
                        "Revenue Share (%)",
                        "ABC Class",
                    ]
                ]
                .head(5)
                .rename(
                    columns={
                        f"Total Revenue ({currency})": f"Revenue ({currency})",
                        "Revenue Share (%)": "Share (%)",
                        "ABC Class": "ABC",
                    }
                )
            )
            self.top_abc_model.set_dataframe(
                top5,
                percent_columns={"Share (%)"},
            )
            self.top_abc_table.setItemDelegateForColumn(
                3, self._overview_abc_delegate
            )
            hdr = self.top_abc_table.horizontalHeader()
            hdr.setStretchLastSection(False)
            hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            for c_idx in (1, 2, 3):
                hdr.setSectionResizeMode(
                    c_idx, QHeaderView.ResizeMode.ResizeToContents
                )
        else:
            self.top_abc_model.set_dataframe(pd.DataFrame())

        # Regions table
        by_region = res.get("by_region")
        if isinstance(by_region, pd.DataFrame) and not by_region.empty:
            sorted_reg = by_region.sort_values("total_revenue", ascending=False)
            tot_r = float(sorted_reg["total_revenue"].sum())
            reg_rows = []
            for reg_name, r in sorted_reg.iterrows():
                rev = float(r["total_revenue"])
                qty = float(r["total_quantity_sold"])
                item = {
                    "Region": str(reg_name),
                    "Quantity Sold": int(qty) if qty.is_integer() else qty,
                    f"Total Revenue ({currency})": rev,
                    "Revenue Share (%)": (rev / tot_r * 100.0) if tot_r else 0.0,
                }
                if "known_profit" in sorted_reg.columns:
                    kp = r["known_profit"]
                    km = r["known_profit_margin_pct"]
                    item[f"Known Profit ({currency})"] = (
                        "N/A" if pd.isna(kp) else float(kp)
                    )
                    item["Known Margin (%)"] = (
                        "N/A" if pd.isna(km) else float(km)
                    )
                reg_rows.append(item)
            self.regions_table_card.set_dataframe(
                pd.DataFrame(reg_rows),
                percent_columns={"Revenue Share (%)", "Known Margin (%)"},
            )
        else:
            self.regions_table_card.set_dataframe(pd.DataFrame())

        # Payments table
        by_pay = res.get("by_payment_method")
        if isinstance(by_pay, pd.DataFrame) and not by_pay.empty:
            sorted_pay = by_pay.sort_values("total_revenue", ascending=False)
            tot_p = float(sorted_pay["total_revenue"].sum())
            pay_rows = []
            for pay_name, r in sorted_pay.iterrows():
                rev = float(r["total_revenue"])
                qty = float(r["total_quantity_sold"])
                orders = int(r["total_orders"]) if "total_orders" in sorted_pay.columns else 0
                pay_rows.append({
                    "Payment Method": str(pay_name),
                    "Total Orders": orders,
                    "Quantity Sold": int(qty) if qty.is_integer() else qty,
                    f"Total Revenue ({currency})": rev,
                    "Revenue Share (%)": (rev / tot_p * 100.0) if tot_p else 0.0,
                })
            self.payments_table_card.set_dataframe(
                pd.DataFrame(pay_rows),
                percent_columns={"Revenue Share (%)"},
            )
        else:
            self.payments_table_card.set_dataframe(pd.DataFrame())

        # Financials Tab: Period Growth + Product Profitability
        growth = res.get("growth_rates") or {}
        period_df = growth.get("period_summary")
        if isinstance(period_df, pd.DataFrame) and not period_df.empty:
            p_rows = []
            has_p_cost = "known_profit" in period_df.columns
            for _, r in period_df.iterrows():
                rg = r["revenue_growth_pct"]
                row_dict: dict = {
                    "Period": str(r["period"]),
                    f"Revenue ({currency})": float(r["revenue"]),
                    "Revenue Growth (%)": "N/A" if pd.isna(rg) else float(rg),
                }
                if has_p_cost:
                    kc = r["known_cost"]
                    kp = r["known_profit"]
                    pg = r["profit_growth_pct"]
                    rc = r.get("revenue_coverage_pct", 0.0)
                    row_dict[f"Known Cost ({currency})"] = (
                        "N/A" if pd.isna(kc) else float(kc)
                    )
                    row_dict[f"Known Profit ({currency})"] = (
                        "N/A" if pd.isna(kp) else float(kp)
                    )
                    row_dict["Profit Growth (%)"] = (
                        "N/A" if pd.isna(pg) else float(pg)
                    )
                    row_dict["Revenue Coverage (%)"] = (
                        0.0 if pd.isna(rc) else float(rc)
                    )
                p_rows.append(row_dict)
            self.period_growth_card.set_dataframe(
                pd.DataFrame(p_rows),
                percent_columns={
                    "Revenue Growth (%)",
                    "Profit Growth (%)",
                    "Revenue Coverage (%)",
                },
                signed_color_columns={"Revenue Growth (%)", "Profit Growth (%)"},
            )
        else:
            self.period_growth_card.set_dataframe(pd.DataFrame())

        if (
            isinstance(by_product, pd.DataFrame)
            and not by_product.empty
            and "known_profit" in by_product.columns
        ):
            prof_rows = []
            for prod_name, r in by_product.sort_values(
                "total_revenue", ascending=False
            ).iterrows():
                kc = r["known_cost"]
                kp = r["known_profit"]
                km = r["known_profit_margin_pct"]
                prof_rows.append({
                    "Product": str(prod_name),
                    f"Total Revenue ({currency})": float(r["total_revenue"]),
                    f"Known Revenue ({currency})": float(r["known_revenue"]),
                    f"Known Cost ({currency})": "N/A" if pd.isna(kc) else float(kc),
                    f"Known Profit ({currency})": "N/A" if pd.isna(kp) else float(kp),
                    "Known Profit Margin (%)": "N/A" if pd.isna(km) else float(km),
                    "Record Coverage (%)": float(r["record_coverage_pct"]),
                    "Revenue Coverage (%)": float(r["revenue_coverage_pct"]),
                })
            self.product_profit_card.set_dataframe(
                pd.DataFrame(prof_rows),
                percent_columns={
                    "Known Profit Margin (%)",
                    "Record Coverage (%)",
                    "Revenue Coverage (%)",
                },
            )
        else:
            self.product_profit_card.set_dataframe(pd.DataFrame())

        # Returns Tab
        c_rep = result.cleaning_report or {}
        returns_df = c_rep.get("potential_returns_df")
        if isinstance(returns_df, pd.DataFrame) and not returns_df.empty:
            self.returns_table_card.set_dataframe(returns_df)
            self.returns_stack.setCurrentIndex(1)
        else:
            self.returns_table_card.set_dataframe(pd.DataFrame())
            self.returns_stack.setCurrentIndex(0)

    def _on_chart_switched(self, idx: int, _label: str) -> None:
        self._current_chart_idx = idx
        self._render_active_chart()

    def _render_active_chart(self) -> None:
        self.figure.clear()
        if self._result is None or self._result.analysis_results is None:
            self.canvas.draw_idle()
            return

        res = self._result.analysis_results
        cur = self._currency
        ax = self.figure.add_subplot(111)
        ax.set_facecolor("#FFFFFF")
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color("#CBD5E1")

        idx = self._current_chart_idx

        if idx == 0:
            self.chart_card_title.setText(f"Top Products ({cur})")
            df = res.get("by_product")
            if isinstance(df, pd.DataFrame) and not df.empty:
                top = df.sort_values("total_revenue", ascending=False).head(8)
                labels = [_shorten_label(str(x), 16) for x in top.index]
                revs = top["total_revenue"].to_numpy(dtype=float)
                has_prof = (
                    "known_profit" in top.columns
                    and bool(top["known_profit"].notna().any())
                )
                x_pos = list(range(len(labels)))
                if has_prof:
                    w = 0.38
                    profs = top["known_profit"].fillna(0.0).to_numpy(dtype=float)
                    ax.bar(
                        [x - w / 2 for x in x_pos],
                        revs,
                        width=w,
                        color=ACCENT_BLUE,
                        label="Revenue",
                        zorder=3,
                    )
                    ax.bar(
                        [x + w / 2 for x in x_pos],
                        profs,
                        width=w,
                        color=BADGE_SUCCESS_FG,
                        label="Known Profit",
                        zorder=3,
                    )
                    ax.legend(frameon=False, fontsize=9, loc="upper right")
                else:
                    bars = ax.bar(
                        x_pos, revs, width=0.52, color=PRIMARY_NAVY, zorder=3
                    )
                    ax.bar_label(
                        bars,
                        labels=[f"{v:,.0f}" for v in revs],
                        padding=3,
                        fontsize=8,
                        color=TEXT_SECONDARY,
                    )
                needs_rot = len(labels) > 6 or any(
                    len(lbl) > 14 for lbl in labels
                )
                ax.set_xticks(x_pos)
                ax.set_xticklabels(
                    labels,
                    rotation=22 if needs_rot else 0,
                    ha="right" if needs_rot else "center",
                    fontsize=9,
                    color=TEXT_SECONDARY,
                )
                ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
                ax.grid(axis="y", linestyle="--", alpha=0.45, color="#DCE3ED", zorder=0)
                ax.margins(y=0.18)
            else:
                self._draw_empty_chart_note(ax, "No product breakdown available")

        elif idx == 1:
            self.chart_card_title.setText(f"Revenue by Region ({cur})")
            df = res.get("by_region")
            if isinstance(df, pd.DataFrame) and not df.empty:
                top = df.sort_values("total_revenue", ascending=False).head(8)
                # Reverse so highest region sits at the TOP of barh.
                top_rev = top.iloc[::-1]
                labels = [_shorten_label(str(x), 20) for x in top_rev.index]
                vals = top_rev["total_revenue"].to_numpy(dtype=float)
                bars = ax.barh(labels, vals, height=0.52, color=ACCENT_BLUE, zorder=3)
                ax.bar_label(
                    bars,
                    labels=[f" {v:,.0f}" for v in vals],
                    padding=3,
                    fontsize=8,
                    color=TEXT_SECONDARY,
                )
                ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
                ax.grid(axis="x", linestyle="--", alpha=0.45, color="#DCE3ED", zorder=0)
                ax.margins(x=0.20)
            else:
                self._draw_empty_chart_note(ax, "No regional breakdown available")

        elif idx == 2:
            self.chart_card_title.setText(f"Period Revenue Trend ({cur})")
            growth = res.get("growth_rates") or {}
            p_df = growth.get("period_summary")
            if isinstance(p_df, pd.DataFrame) and not p_df.empty:
                periods = [str(p) for p in p_df["period"]]
                revs = p_df["revenue"].to_numpy(dtype=float)
                x_idx = list(range(len(periods)))
                ax.plot(
                    x_idx,
                    revs,
                    color=PRIMARY_NAVY,
                    linewidth=2.0,
                    marker="o",
                    markersize=4,
                    zorder=4,
                )
                ax.fill_between(
                    x_idx, revs, color=ACCENT_BLUE, alpha=0.12, zorder=2
                )
                step = max(1, len(periods) // 6)
                tick_positions = x_idx[::step]
                ax.set_xticks(tick_positions)
                ax.set_xticklabels(
                    [_shorten_label(periods[i], 12) for i in tick_positions],
                    rotation=20,
                    ha="right",
                    fontsize=8,
                    color=TEXT_SECONDARY,
                )
                ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
                ax.grid(axis="y", linestyle="--", alpha=0.45, color="#DCE3ED", zorder=0)
                ax.margins(y=0.16)
            else:
                self._draw_empty_chart_note(
                    ax, "Map an order_date column to view revenue trends"
                )

        else:
            self.chart_card_title.setText(f"Revenue by Payment Method ({cur})")
            df = res.get("by_payment_method")
            if isinstance(df, pd.DataFrame) and not df.empty:
                top = df.sort_values("total_revenue", ascending=False)
                labels = [_shorten_label(str(x), 18) for x in top.index]
                vals = top["total_revenue"].to_numpy(dtype=float)
                x_pos = list(range(len(labels)))
                bars = ax.bar(
                    x_pos, vals, width=0.48, color=PRIMARY_NAVY, zorder=3
                )
                ax.bar_label(
                    bars,
                    labels=[f"{v:,.0f}" for v in vals],
                    padding=3,
                    fontsize=8,
                    color=TEXT_SECONDARY,
                )
                needs_rot_pay = len(labels) > 6 or any(
                    len(lbl) > 14 for lbl in labels
                )
                ax.set_xticks(x_pos)
                ax.set_xticklabels(
                    labels,
                    rotation=22 if needs_rot_pay else 0,
                    ha="right" if needs_rot_pay else "center",
                    fontsize=9,
                    color=TEXT_SECONDARY,
                )
                ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
                ax.grid(axis="y", linestyle="--", alpha=0.45, color="#DCE3ED", zorder=0)
                ax.margins(y=0.18)
            else:
                self._draw_empty_chart_note(
                    ax, "No payment method breakdown available"
                )

        ax.tick_params(axis="both", colors=TEXT_SECONDARY, labelsize=8.5)
        self.figure.tight_layout(pad=1.2)
        self.canvas.draw_idle()

    @staticmethod
    def _draw_empty_chart_note(ax, message: str) -> None:
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ("left", "bottom"):
            ax.spines[sp].set_visible(False)
        ax.text(
            0.5,
            0.5,
            message,
            ha="center",
            va="center",
            fontsize=10,
            color=TEXT_MUTED,
            transform=ax.transAxes,
        )
