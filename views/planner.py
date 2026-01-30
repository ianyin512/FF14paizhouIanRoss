from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional
import uuid
import json

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QTableWidget, QTableWidgetItem,
    QMessageBox, QLineEdit, QSpinBox, QGroupBox,
    QFileDialog
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QGuiApplication

from storage import load_skill_db


@dataclass
class TimelineEvent:
    id: str
    time: int
    name: str


@dataclass
class PlanAction:
    id: str
    event_id: str
    time: int
    mech_name: str
    skill_id: str
    skill_name: str
    source_job: str
    cooldown: int


class PlannerPage(QWidget):
    go_back = Signal()

    def __init__(self):
        super().__init__()

        # 数据
        self.skill_db: Optional[Dict[str, Any]] = None
        self.selected_jobs: set[str] = set()

        self.timeline: List[TimelineEvent] = []
        self.plan: List[PlanAction] = []

        # UI 根布局
        root = QVBoxLayout()

        title = QLabel("排轴使用者（时间轴 + 团减排轴）")
        title.setStyleSheet("font-size: 20px; font-weight: bold;")
        root.addWidget(title)

        # 主区域：左（职业+时间轴+排轴） / 右（技能池）
        main = QHBoxLayout()

        # ========== 左侧 ==========
        left_col = QVBoxLayout()

        # (A) 职业选择
        jobs_box = QGroupBox("1) 选择团队职业（可多选）")
        jobs_layout = QVBoxLayout()
        self.job_list = QListWidget()
        jobs_layout.addWidget(self.job_list)

        jobs_btn_row = QHBoxLayout()
        self.btn_clear_jobs = QPushButton("清空职业选择")
        self.btn_refresh_db = QPushButton("刷新数据（读取 skill_db.json）")
        jobs_btn_row.addWidget(self.btn_clear_jobs)
        jobs_btn_row.addWidget(self.btn_refresh_db)
        jobs_layout.addLayout(jobs_btn_row)

        jobs_box.setLayout(jobs_layout)
        left_col.addWidget(jobs_box)

        # (B) 时间轴输入
        tl_box = QGroupBox("2) 输入 Boss 时间轴（时间 + 机制名）")
        tl_layout = QVBoxLayout()

        tl_input_row = QHBoxLayout()
        self.input_time = QSpinBox()
        self.input_time.setRange(0, 9999)
        self.input_time.setSuffix(" s")
        self.input_time.setValue(10)

        self.input_mech = QLineEdit()
        self.input_mech.setPlaceholderText("机制名字，例如：Raidwide AOE")

        self.btn_add_event = QPushButton("添加机制")

        tl_input_row.addWidget(QLabel("时间："))
        tl_input_row.addWidget(self.input_time)
        tl_input_row.addWidget(QLabel("机制："))
        tl_input_row.addWidget(self.input_mech, 1)
        tl_input_row.addWidget(self.btn_add_event)
        tl_layout.addLayout(tl_input_row)

        self.timeline_list = QListWidget()
        tl_layout.addWidget(self.timeline_list)

        tl_btn_row = QHBoxLayout()
        self.btn_remove_event = QPushButton("删除选中机制（并删除其排轴）")
        self.btn_clear_timeline = QPushButton("清空时间轴（并清空排轴）")
        tl_btn_row.addWidget(self.btn_remove_event)
        tl_btn_row.addWidget(self.btn_clear_timeline)
        tl_layout.addLayout(tl_btn_row)

        # 导入/导出（时间轴）
        tl_io_row = QHBoxLayout()
        self.btn_export_timeline = QPushButton("导出时间轴 JSON")
        self.btn_import_timeline = QPushButton("导入时间轴 JSON")
        tl_io_row.addWidget(self.btn_export_timeline)
        tl_io_row.addWidget(self.btn_import_timeline)
        tl_layout.addLayout(tl_io_row)

        tl_tip = QLabel("提示：左侧选机制点 → 右侧选技能 → 点击“添加到选中机制”。")
        tl_tip.setStyleSheet("color: #666;")
        tl_layout.addWidget(tl_tip)

        tl_box.setLayout(tl_layout)
        left_col.addWidget(tl_box, 2)

        # (C) 排轴表（计划）
        plan_box = QGroupBox("3) 排轴（自动检测 CD 冲突）")
        plan_layout = QVBoxLayout()

        self.plan_table = QTableWidget()
        self.plan_table.setColumnCount(6)
        self.plan_table.setHorizontalHeaderLabels(["时间", "机制", "技能", "CD", "来源", "状态"])
        self.plan_table.horizontalHeader().setStretchLastSection(True)
        plan_layout.addWidget(self.plan_table)

        plan_btn_row = QHBoxLayout()
        self.btn_remove_action = QPushButton("删除选中排轴条目")
        self.btn_clear_plan = QPushButton("清空排轴")
        plan_btn_row.addWidget(self.btn_remove_action)
        plan_btn_row.addWidget(self.btn_clear_plan)
        plan_layout.addLayout(plan_btn_row)

        # 导入/导出（排轴）
        plan_io_row = QHBoxLayout()
        self.btn_export_plan = QPushButton("导出排轴 JSON")
        self.btn_import_plan = QPushButton("导入排轴 JSON")
        plan_io_row.addWidget(self.btn_export_plan)
        plan_io_row.addWidget(self.btn_import_plan)
        plan_layout.addLayout(plan_io_row)

        # 分享文本
        share_row = QHBoxLayout()
        self.btn_copy_share = QPushButton("复制分享文本（到剪贴板）")
        share_row.addWidget(self.btn_copy_share)
        plan_layout.addLayout(share_row)

        plan_box.setLayout(plan_layout)
        left_col.addWidget(plan_box, 2)

        main.addLayout(left_col, 3)

        # ========== 右侧 ==========
        right_col = QVBoxLayout()

        skills_box = QGroupBox("团队团减技能池（只显示该组合拥有的团减）")
        skills_layout = QVBoxLayout()

        self.skill_table = QTableWidget()
        self.skill_table.setColumnCount(3)
        self.skill_table.setHorizontalHeaderLabels(["技能", "CD(秒)", "来源职业"])
        self.skill_table.horizontalHeader().setStretchLastSection(True)
        skills_layout.addWidget(self.skill_table)

        self.btn_add_skill_to_event = QPushButton("→ 添加到选中机制")
        skills_layout.addWidget(self.btn_add_skill_to_event)

        skills_help = QLabel("操作：左侧选机制点 → 右侧点选技能行 → 点击“添加到选中机制”。")
        skills_help.setStyleSheet("color: #666;")
        skills_layout.addWidget(skills_help)

        skills_box.setLayout(skills_layout)
        right_col.addWidget(skills_box, 1)

        main.addLayout(right_col, 2)

        root.addLayout(main)

        # 底部返回
        bottom = QHBoxLayout()
        bottom.addStretch()
        back_btn = QPushButton("← 返回入口")
        bottom.addWidget(back_btn)
        root.addLayout(bottom)

        self.setLayout(root)

        # 信号绑定
        back_btn.clicked.connect(self.go_back.emit)

        # Job
        self.job_list.itemChanged.connect(self.on_job_item_changed)
        self.btn_clear_jobs.clicked.connect(self.clear_jobs)
        self.btn_refresh_db.clicked.connect(self.refresh_from_disk)

        # Timeline
        self.btn_add_event.clicked.connect(self.add_event)
        self.btn_remove_event.clicked.connect(self.remove_selected_event)
        self.btn_clear_timeline.clicked.connect(self.clear_timeline)
        self.btn_export_timeline.clicked.connect(self.export_timeline_json)
        self.btn_import_timeline.clicked.connect(self.import_timeline_json)

        # Plan
        self.btn_add_skill_to_event.clicked.connect(self.add_selected_skill_to_selected_event)
        self.btn_remove_action.clicked.connect(self.remove_selected_action)
        self.btn_clear_plan.clicked.connect(self.clear_plan)
        self.btn_export_plan.clicked.connect(self.export_plan_json)
        self.btn_import_plan.clicked.connect(self.import_plan_json)
        self.btn_copy_share.clicked.connect(self.copy_share_text)

    # ----------------------------
    # 数据加载
    # ----------------------------
    def refresh_from_disk(self):
        """进入页面或用户点击刷新时调用：读取 skill_db.json 并刷新职业列表 + 技能池"""
        try:
            self.skill_db = load_skill_db()
        except Exception as e:
            QMessageBox.critical(self, "加载失败", f"读取 skill_db.json 失败：\n{e}")
            return

        self.populate_job_list()
        self.update_team_skill_pool()
        self.render_timeline_list()
        self.render_plan_table()

    # ----------------------------
    # 职业选择
    # ----------------------------
    def populate_job_list(self):
        self.job_list.blockSignals(True)
        self.job_list.clear()

        jobs = sorted(self.skill_db.get("jobs", {}).keys()) if self.skill_db else []
        for job in jobs:
            item = QListWidgetItem(job)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if job in self.selected_jobs else Qt.Unchecked)
            self.job_list.addItem(item)

        self.job_list.blockSignals(False)

    def on_job_item_changed(self, item: QListWidgetItem):
        job = item.text()
        if item.checkState() == Qt.Checked:
            self.selected_jobs.add(job)
        else:
            self.selected_jobs.discard(job)
        self.update_team_skill_pool()

    def clear_jobs(self):
        self.selected_jobs.clear()
        self.populate_job_list()
        self.update_team_skill_pool()

    # ----------------------------
    # 时间轴（机制点）
    # ----------------------------
    def add_event(self):
        t = int(self.input_time.value())
        name = (self.input_mech.text() or "").strip()

        if t <= 0 or not name:
            QMessageBox.warning(self, "输入无效", "请输入有效时间（>0）和机制名称。")
            return

        ev = TimelineEvent(id=str(uuid.uuid4()), time=t, name=name)
        self.timeline.append(ev)
        self.timeline.sort(key=lambda x: (x.time, x.name))

        self.input_mech.clear()
        self.render_timeline_list()
        self.render_plan_table()

    def get_selected_event_id(self) -> Optional[str]:
        item = self.timeline_list.currentItem()
        if not item:
            return None
        return item.data(Qt.UserRole)

    def get_selected_event(self) -> Optional[TimelineEvent]:
        ev_id = self.get_selected_event_id()
        if not ev_id:
            return None
        for e in self.timeline:
            if e.id == ev_id:
                return e
        return None

    def remove_selected_event(self):
        ev = self.get_selected_event()
        if not ev:
            QMessageBox.information(self, "未选择", "请先在时间轴列表中选择一个机制点。")
            return

        # 删除该事件
        self.timeline = [e for e in self.timeline if e.id != ev.id]
        # 删除该事件下所有排轴条目（Step5 核心）
        self.plan = [a for a in self.plan if a.event_id != ev.id]

        self.render_timeline_list()
        self.render_plan_table()

    def clear_timeline(self):
        # 清空时间轴时，排轴也清空（你要的是一致性）
        self.timeline.clear()
        self.plan.clear()
        self.render_timeline_list()
        self.render_plan_table()

    def render_timeline_list(self):
        self.timeline_list.clear()
        for e in self.timeline:
            item = QListWidgetItem(f"{e.time:>4}s  |  {e.name}")
            item.setData(Qt.UserRole, e.id)
            self.timeline_list.addItem(item)

    # ----------------------------
    # 团队技能池（右侧）
    # ----------------------------
    def build_team_mitigation_skills(self) -> List[Dict[str, Any]]:
        """
        返回：
        [{"id","name","cooldown","sourceJob","type"}...]
        """
        if not self.skill_db:
            return []

        jobs_map = self.skill_db.get("jobs", {})
        skills_map = self.skill_db.get("skills", {})

        collected: List[Dict[str, Any]] = []
        seen = set()

        for job in sorted(self.selected_jobs):
            for skill_id in jobs_map.get(job, []):
                skill = skills_map.get(skill_id)
                if not skill:
                    continue
                if skill.get("type") != "mitigation":
                    continue

                key = (skill_id, job)
                if key in seen:
                    continue
                seen.add(key)

                collected.append({
                    "id": skill_id,
                    "name": skill.get("name", skill_id),
                    "cooldown": int(skill.get("cooldown", 0)),
                    "sourceJob": job,
                    "type": "mitigation",
                })

        collected.sort(key=lambda x: (x["cooldown"], x["name"]))
        return collected

    def update_team_skill_pool(self):
        self.skill_table.setRowCount(0)
        skills = self.build_team_mitigation_skills()

        for r, s in enumerate(skills):
            self.skill_table.insertRow(r)

            name_item = QTableWidgetItem(s["name"])
            name_item.setFlags(name_item.flags() & ~name_item.flags().ItemIsEditable)

            cd_item = QTableWidgetItem(str(s["cooldown"]))
            cd_item.setTextAlignment(Qt.AlignCenter)
            cd_item.setFlags(cd_item.flags() & ~cd_item.flags().ItemIsEditable)

            job_item = QTableWidgetItem(s["sourceJob"])
            job_item.setTextAlignment(Qt.AlignCenter)
            job_item.setFlags(job_item.flags() & ~job_item.flags().ItemIsEditable)

            # 关键：把 skill_id 存在 UserRole，后续不用“反查”
            name_item.setData(Qt.UserRole, s["id"])

            self.skill_table.setItem(r, 0, name_item)
            self.skill_table.setItem(r, 1, cd_item)
            self.skill_table.setItem(r, 2, job_item)

    def get_selected_skill_row_data(self) -> Optional[Dict[str, Any]]:
        row = self.skill_table.currentRow()
        if row < 0:
            return None

        name_item = self.skill_table.item(row, 0)
        if not name_item:
            return None

        skill_id = name_item.data(Qt.UserRole)
        name = name_item.text()
        cd = int(self.skill_table.item(row, 1).text())
        source_job = self.skill_table.item(row, 2).text()

        return {"id": skill_id, "name": name, "cooldown": cd, "sourceJob": source_job}

    # ----------------------------
    # 排轴（Plan）
    # ----------------------------
    def add_selected_skill_to_selected_event(self):
        ev = self.get_selected_event()
        if not ev:
            QMessageBox.information(self, "未选择机制", "请先在左侧时间轴列表中选择一个机制点。")
            return

        skill = self.get_selected_skill_row_data()
        if not skill:
            QMessageBox.information(self, "未选择技能", "请先在右侧技能池中选择一条技能。")
            return

        action = PlanAction(
            id=str(uuid.uuid4()),
            event_id=ev.id,
            time=ev.time,
            mech_name=ev.name,
            skill_id=skill["id"],
            skill_name=skill["name"],
            source_job=skill["sourceJob"],
            cooldown=int(skill["cooldown"]),
        )
        self.plan.append(action)
        self.plan.sort(key=lambda x: (x.time, x.skill_name, x.source_job))
        self.render_plan_table()

    def remove_selected_action(self):
        row = self.plan_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "未选择", "请先在排轴表格中选择一条记录。")
            return
        action_id = self.plan_table.item(row, 0).data(Qt.UserRole)
        self.plan = [a for a in self.plan if a.id != action_id]
        self.render_plan_table()

    def clear_plan(self):
        self.plan.clear()
        self.render_plan_table()

    def check_cooldown_conflicts(self) -> Dict[str, Dict[str, Any]]:
        """
        冲突定义：同一个技能（skill_id）上次使用时间到当前时间间隔 < cooldown
        返回：action_id -> {"ok": bool, "msg": str}
        """
        result: Dict[str, Dict[str, Any]] = {}
        last_used: Dict[str, int] = {}

        actions_sorted = sorted(self.plan, key=lambda x: (x.time, x.skill_id, x.id))
        for a in actions_sorted:
            ok = True
            msg = "OK"

            if a.skill_id in last_used:
                dt = a.time - last_used[a.skill_id]
                if dt < a.cooldown:
                    ok = False
                    remaining = a.cooldown - dt
                    msg = f"冲突：剩余 {remaining}s"

            last_used[a.skill_id] = a.time
            result[a.id] = {"ok": ok, "msg": msg}

        return result

    def render_plan_table(self):
        self.plan_table.setRowCount(0)

        conflicts = self.check_cooldown_conflicts()
        actions_sorted = sorted(self.plan, key=lambda x: (x.time, x.skill_name, x.source_job))

        for r, a in enumerate(actions_sorted):
            self.plan_table.insertRow(r)

            t_item = QTableWidgetItem(f"{a.time}s")
            t_item.setData(Qt.UserRole, a.id)  # 用于删除
            t_item.setTextAlignment(Qt.AlignCenter)
            t_item.setFlags(t_item.flags() & ~t_item.flags().ItemIsEditable)

            mech_item = QTableWidgetItem(a.mech_name)
            mech_item.setFlags(mech_item.flags() & ~mech_item.flags().ItemIsEditable)

            skill_item = QTableWidgetItem(a.skill_name)
            skill_item.setFlags(skill_item.flags() & ~skill_item.flags().ItemIsEditable)

            cd_item = QTableWidgetItem(str(a.cooldown))
            cd_item.setTextAlignment(Qt.AlignCenter)
            cd_item.setFlags(cd_item.flags() & ~cd_item.flags().ItemIsEditable)

            job_item = QTableWidgetItem(a.source_job)
            job_item.setTextAlignment(Qt.AlignCenter)
            job_item.setFlags(job_item.flags() & ~job_item.flags().ItemIsEditable)

            st = conflicts.get(a.id, {"ok": True, "msg": "OK"})
            status_item = QTableWidgetItem(st["msg"])
            status_item.setTextAlignment(Qt.AlignCenter)
            status_item.setFlags(status_item.flags() & ~status_item.flags().ItemIsEditable)

            if not st["ok"]:
                for item in [t_item, mech_item, skill_item, cd_item, job_item, status_item]:
                    item.setBackground(Qt.GlobalColor.yellow)

            self.plan_table.setItem(r, 0, t_item)
            self.plan_table.setItem(r, 1, mech_item)
            self.plan_table.setItem(r, 2, skill_item)
            self.plan_table.setItem(r, 3, cd_item)
            self.plan_table.setItem(r, 4, job_item)
            self.plan_table.setItem(r, 5, status_item)

    # ----------------------------
    # 导入/导出：时间轴
    # ----------------------------
    def export_timeline_json(self):
        if not self.timeline:
            QMessageBox.information(self, "无数据", "当前时间轴为空，无需导出。")
            return

        path, _ = QFileDialog.getSaveFileName(self, "导出时间轴 JSON", "timeline.json", "JSON Files (*.json)")
        if not path:
            return

        payload = {
            "version": 1,
            "timeline": [asdict(e) for e in self.timeline]
        }
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"写入失败：\n{e}")
            return

        QMessageBox.information(self, "导出成功", f"已导出到：\n{path}")

    def import_timeline_json(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入时间轴 JSON", "", "JSON Files (*.json)")
        if not path:
            return

        try:
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)
        except Exception as e:
            QMessageBox.critical(self, "导入失败", f"读取失败：\n{e}")
            return

        timeline = payload.get("timeline")
        if not isinstance(timeline, list):
            QMessageBox.warning(self, "格式错误", "文件缺少 timeline 数组。")
            return

        # 导入：替换当前时间轴，同时清空排轴（避免 event_id 不匹配）
        new_tl: List[TimelineEvent] = []
        for item in timeline:
            try:
                new_tl.append(TimelineEvent(
                    id=str(item.get("id") or uuid.uuid4()),
                    time=int(item["time"]),
                    name=str(item["name"])
                ))
            except Exception:
                continue

        new_tl.sort(key=lambda x: (x.time, x.name))
        self.timeline = new_tl
        self.plan.clear()

        self.render_timeline_list()
        self.render_plan_table()
        QMessageBox.information(self, "导入成功", "时间轴已导入（排轴已清空以保持一致）。")

    # ----------------------------
    # 导入/导出：排轴
    # ----------------------------
    def export_plan_json(self):
        if not self.plan:
            QMessageBox.information(self, "无数据", "当前排轴为空，无需导出。")
            return

        path, _ = QFileDialog.getSaveFileName(self, "导出排轴 JSON", "plan.json", "JSON Files (*.json)")
        if not path:
            return

        payload = {
            "version": 1,
            "plan": [asdict(a) for a in self.plan]
        }
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"写入失败：\n{e}")
            return

        QMessageBox.information(self, "导出成功", f"已导出到：\n{path}")

    def import_plan_json(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入排轴 JSON", "", "JSON Files (*.json)")
        if not path:
            return

        try:
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)
        except Exception as e:
            QMessageBox.critical(self, "导入失败", f"读取失败：\n{e}")
            return

        plan = payload.get("plan")
        if not isinstance(plan, list):
            QMessageBox.warning(self, "格式错误", "文件缺少 plan 数组。")
            return

        # 允许导入，但要检查 event_id 是否存在于当前 timeline
        timeline_ids = {e.id for e in self.timeline}
        if not timeline_ids:
            QMessageBox.warning(self, "无法导入", "请先准备时间轴（当前时间轴为空）。")
            return

        imported: List[PlanAction] = []
        skipped = 0

        for item in plan:
            try:
                event_id = str(item["event_id"])
                if event_id not in timeline_ids:
                    skipped += 1
                    continue

                imported.append(PlanAction(
                    id=str(item.get("id") or uuid.uuid4()),
                    event_id=event_id,
                    time=int(item["time"]),
                    mech_name=str(item.get("mech_name", "")),
                    skill_id=str(item["skill_id"]),
                    skill_name=str(item["skill_name"]),
                    source_job=str(item["source_job"]),
                    cooldown=int(item["cooldown"]),
                ))
            except Exception:
                skipped += 1

        self.plan = sorted(imported, key=lambda x: (x.time, x.skill_name, x.source_job))
        self.render_plan_table()

        if skipped > 0:
            QMessageBox.information(self, "导入完成", f"导入排轴完成，跳过 {skipped} 条（event_id 不匹配或格式错误）。")
        else:
            QMessageBox.information(self, "导入成功", "排轴已导入。")

    # ----------------------------
    # 分享文本
    # ----------------------------
    def copy_share_text(self):
        if not self.timeline:
            QMessageBox.information(self, "无数据", "当前时间轴为空。")
            return

        # 时间轴按 time 分组，列出该时间点所有技能
        actions_by_event: Dict[str, List[PlanAction]] = {}
        for a in self.plan:
            actions_by_event.setdefault(a.event_id, []).append(a)

        for k in actions_by_event:
            actions_by_event[k].sort(key=lambda x: (x.skill_name, x.source_job))

        jobs_str = "+".join(sorted(self.selected_jobs)) if self.selected_jobs else "(未选择队伍)"
        lines = []
        lines.append(f"队伍：{jobs_str}")
        lines.append("—— 时间轴 / 团减排轴 ——")

        for e in sorted(self.timeline, key=lambda x: (x.time, x.name)):
            lines.append(f"{e.time:>4}s | {e.name}")
            acts = actions_by_event.get(e.id, [])
            if not acts:
                lines.append("      - （无）")
            else:
                for a in acts:
                    lines.append(f"      - {a.skill_name} ({a.source_job}) CD {a.cooldown}s")
        text = "\n".join(lines)

        QGuiApplication.clipboard().setText(text)
        QMessageBox.information(self, "已复制", "分享文本已复制到剪贴板。")
