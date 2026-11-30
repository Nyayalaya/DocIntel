"""Modular database seeders."""

from docintel.modules.identity.seeders.base import BaseSeeder
from docintel.modules.identity.seeders.permission_seeder import PermissionSeeder
from docintel.modules.identity.seeders.role_seeder import RoleSeeder
from docintel.modules.identity.seeders.runner import run_all_seeders
from docintel.modules.identity.seeders.tenant_seeder import TenantSeeder
from docintel.modules.identity.seeders.user_seeder import UserSeeder

__all__ = [
    "BaseSeeder",
    "PermissionSeeder",
    "RoleSeeder",
    "TenantSeeder",
    "UserSeeder",
    "run_all_seeders",
]
