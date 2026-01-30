from __future__ import annotations

import re
import uuid

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox,
    QTableWidget, QTableWidgetItem,
    QSpinBox, QMessageBox, QLineEdit, QGroupBox
)
from PySide6.QtCore import Signal, Qt

from storage import load_skill_db, save_skill_db


def slugify_skill_id(name: str) -> str:
    """
    把中文/任意输入转成一个稳定的 skill_id：
    - 优先用 uuid（最稳，不会冲突）
    你也可以改成拼音/英文，但 uuid 省事且可靠。
    """
    return "skill_" + uuid.uuid4().hex[:10]


class EditorPage(QWidget):
    go_back = Signal()

    def __init__(self):
        super().__init__()

        self.skill_db = load_skill_db()

        main_layout = QVBoxLayout()

        # 标题
        title = QLabel("减伤技能编辑者")
        title.setStyleSheet("font-size: 20px; font-weight: bold;")
        main_layout.addWidget(title)

        # 顶部：职业选择 + 刷新
        top_row = QHBoxLayout()
        job_label = QLabel("选择职业：")
        self.job_combo = QComboBox()
        self.job_combo.addItems(sorted(self.skill_db["jobs"].keys()))

        refresh_btn = QPushButton("刷新数据")
        refresh_btn.clicked.connect(self.reload_from_disk)

        top_row.addWidget(job_label)
        top_row.addWidget(self.job_combo)
        top_row.addStretch()
        top_row.addWidget(refresh_btn)
        main_layout.addLayout(top_row)

        # 新增技能区域
        add_box = QGroupBox("新增团减技能（添加到当前职业）")
        add_layout = QHBoxLayout()

        self.new_skill_name = QLineEdit()
        self.new_skill_name.setPlaceholderText("技能名称（例如：节制 / 终极之星 / 光之心）")

        self.new_skill_cd = QSpinBox()
        self.new_skill_cd.setRange(0, 300)
        self.new_skill_cd.setValue(90)
        self.new_skill_cd.setSuffix(" s")

        self.btn_add_skill = QPushButton("＋ 添加")
        self.btn_add_skill.clicked.connect(self.add_skill_to_current_job)

        add_layout.addWidget(QLabel("名称："))
        add_layout.addWidget(self.new_skill_name, 1)
        add_layout.addWidget(QLabel("CD："))
        add_layout.addWidget(self.new_skill_cd)
        add_layout.addWidget(self.btn_add_skill)

        add_box.setLayout(add_layout)
        main_layout.addWidget(add_box)

        # 技能表格
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["技能名称", "冷却时间(秒)", "操作"])
        self.table.horizontalHeader().setStretchLastSection(True)
        main_layout.addWidget(self.table, 1)

        # 底部按钮区
        btn_layout = QHBoxLayout()
        self.save_btn = QPushButton("💾 保存")
        back_btn = QPushButton("← 返回入口")
        btn_layout.addStretch()
        btn_layout.addWidget(self.save_btn)
        btn_layout.addWidget(back_btn)
        main_layout.addLayout(btn_layout)

        self.setLayout(main_layout)

        # 信号
        self.job_combo.currentTextChanged.connect(self.load_job_skills)
        self.save_btn.clicked.connect(self.save)
        back_btn.clicked.connect(self.go_back.emit)

        # 初始化
        self.load_job_skills(self.job_combo.currentText())

    # ---------- 数据刷新 ----------
    def reload_from_disk(self):
        self.skill_db = load_skill_db()
        current = self.job_combo.currentText()
        self.job_combo.blockSignals(True)
        self.job_combo.clear()
        self.job_combo.addItems(sorted(self.skill_db["jobs"].keys()))
        # 尽量保持原选择
        idx = self.job_combo.findText(current)
        self.job_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.job_combo.blockSignals(False)
        self.load_job_skills(self.job_combo.currentText())

    # ---------- 列表渲染 ----------
    def load_job_skills(self, job: str):
        self.table.setRowCount(0)

        skill_ids = self.skill_db["jobs"].get(job, [])
        for row, skill_id in enumerate(skill_ids):
            skill = self.skill_db["skills"].get(skill_id, {})
            name = skill.get("name", skill_id)
            cooldown = int(skill.get("cooldown", 0))

            self.table.insertRow(row)

            # 技能名
            name_item = QTableWidgetItem(name)
            name_item.setFlags(name_item.flags() & ~name_item.flags().ItemIsEditable)
            # 存 skill_id 方便删除
            name_item.setData(Qt.UserRole, skill_id)

            # CD 编辑
            cd_spin = QSpinBox()
            cd_spin.setRange(0, 300)
            cd_spin.setValue(cooldown)

            # 删除按钮
            del_btn = QPushButton("删除")
            del_btn.clicked.connect(lambda _, sid=skill_id: self.remove_skill_from_current_job(sid))

            self.table.setItem(row, 0, name_item)
            self.table.setCellWidget(row, 1, cd_spin)
            self.table.setCellWidget(row, 2, del_btn)

    # ---------- 新增技能 ----------
    def add_skill_to_current_job(self):
        job = self.job_combo.currentText()
        name = (self.new_skill_name.text() or "").strip()
        cd = int(self.new_skill_cd.value())

        if not name:
            QMessageBox.warning(self, "输入无效", "请输入技能名称。")
            return

        # 先看看 skills 里有没有同名技能（防止重复）
        # 规则：同名则复用 skill_id（简单处理：找到第一个同名）
        existing_id = None
        for sid, s in self.skill_db.get("skills", {}).items():
            if str(s.get("name", "")).strip() == name:
                existing_id = sid
                break

        if existing_id is None:
            skill_id = slugify_skill_id(name)
            self.skill_db["skills"][skill_id] = {
                "name": name,
                "cooldown": cd,
                "type": "mitigation"
            }
        else:
            skill_id = existing_id
            # 同名技能如果 CD 不一样：这里选择“以新增输入为准”更新一次（更符合编辑者直觉）
            self.skill_db["skills"][skill_id]["cooldown"] = cd
            self.skill_db["skills"][skill_id]["type"] = self.skill_db["skills"][skill_id].get("type", "mitigation")

        # 绑定到当前职业
        job_list = self.skill_db["jobs"].setdefault(job, [])
        if skill_id not in job_list:
            job_list.append(skill_id)

        # 清空输入框 + 刷新表格
        self.new_skill_name.clear()
        self.new_skill_cd.setValue(cd)
        self.load_job_skills(job)

    # ---------- 删除技能（仅从当前职业解绑，不删全局技能定义） ----------
    def remove_skill_from_current_job(self, skill_id: str):
        job = self.job_combo.currentText()
        job_list = self.skill_db["jobs"].get(job, [])
        if skill_id in job_list:
            job_list.remove(skill_id)
        self.load_job_skills(job)

    # ---------- 保存 ----------
    def save(self):
        # 写回每行 CD
        job = self.job_combo.currentText()
        skill_ids = self.skill_db["jobs"].get(job, [])

        # 表格行数应等于 skill_ids
        for row, skill_id in enumerate(skill_ids):
            cd_spin = self.table.cellWidget(row, 1)
            if cd_spin:
                self.skill_db["skills"][skill_id]["cooldown"] = int(cd_spin.value())

        save_skill_db(self.skill_db)
        QMessageBox.information(self, "保存成功", "减伤技能数据已保存。")
