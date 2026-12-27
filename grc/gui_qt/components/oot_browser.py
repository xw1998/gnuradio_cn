from __future__ import absolute_import, print_function

# Standard modules
import logging
import os
import yaml

from qtpy import QtCore, QtWidgets, uic

from .. import base
from ..properties import Paths


# Logging
log = logging.getLogger(f"grc.application.{__name__}")


class OOTBrowser(QtWidgets.QDialog, base.Component):
    data_role = QtCore.Qt.UserRole

    def __init__(self):
        super().__init__()
        uic.loadUi(Paths.RESOURCES + "/oot_browser.ui", self)

        self.setMinimumSize(600, 450)
        self.setModal(True)

        self.setWindowTitle("GRC 树外（OOT）模块")

        self.left_list.currentItemChanged.connect(self.populate_right_view)

        self.manifest_dir = os.path.join(Paths.RESOURCES, "manifests")

        if not os.path.exists(self.manifest_dir):
            return

        for f in os.listdir(self.manifest_dir):
            with open(os.path.join(self.manifest_dir, f), 'r', encoding='utf8') as manifest:
                text = manifest.read()
                yml, desc = text.split("---")
                data = yaml.safe_load(yml)
                data["description"] = desc
                self.validate(data)
                item = QtWidgets.QListWidgetItem()
                item.setText(data["title"])
                item.setData(self.data_role, data)

                self.left_list.addItem(item)

        self.left_list.setCurrentRow(0)

    def validate(self, module) -> bool:
        type_dict = {
            'title': str,
            'brief': str,
            'website': str,
            'dependencies': list,
            'repo': str,
            'copyright_owner': list,
            'gr_supported_version': list,
            'tags': list,
            'license': str,
            'description': str,
            'author': list
        }

        valid = True

        for key, val in type_dict.items():
            if key in module:
                if not type(module.get(key)) == val:
                    log.error(
                        f"OOT 模块 {module.get('title')} 的字段 {key} 类型不正确（应为 {val}，实际为 {type(module.get(key))}），已忽略该模块")
                    valid = False
            else:
                log.error(f"OOT 模块 {module.get('title')} 缺少字段 {key}，已忽略该模块")
                valid = False

        return valid

    def populate_right_view(self):
        module = self.left_list.currentItem().data(self.data_role)

        self.title_label.setText(f"{module.get('title')}")
        self.version_label.setText(f"<b>版本：</b> {module.get('version')}")
        self.brief_label.setText(module.get("brief"))
        if module.get('website'):
            self.website_label.setText(f"**网站：** {module.get('website')}")
        else:
            self.website_label.setText(f'**网站：** 无')
        if module.get("dependencies"):
            self.dep_label.setText(f"<b>依赖项：</b> {'; '.join(module.get('dependencies'))}")
        else:
            self.dep_label.setText("<b>依赖项：</b> 无")
        if module.get('repo'):
            self.repo_label.setText(f"**仓库：** {module.get('repo')}")
        else:
            self.repo_label.setText(f'**仓库：** 无')
        if module.get("copyright_owner"):
            self.copyright_label.setText(f"<b>版权所有者：</b> {', '.join(module.get('copyright_owner'))}")
        else:
            self.copyright_label.setText("<b>版权所有者：</b> 无")
        if type(module.get('gr_supported_version')) == list:
            self.supp_ver_label.setText(
                f"<b>支持的 GNU Radio 版本：</b> {', '.join(module.get('gr_supported_version'))}")
        else:
            self.supp_ver_label.setText("<b>支持的 GNU Radio 版本：</b> 不适用")
            log.error(f"模块 {module.get('title')} 的清单字段 gr_supported_version 无效")

        self.tags_label.setText(f"<b>标签：</b> {'; '.join(module.get('tags'))}")
        self.license_label.setText(f"<b>许可证：</b> {module.get('license')}")
        self.desc_label.setMarkdown("\n" + module.get("description").replace("\t", ""))
        self.author_label.setText(f"**作者：** {', '.join(module.get('author'))}")
