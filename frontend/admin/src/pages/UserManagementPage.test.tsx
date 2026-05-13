import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import UserManagementPage from './UserManagementPage';

const {
  listUsersMock,
  listRolesMock,
  listPermissionsMock,
  listAuditLogsMock,
  checkUsernameMock,
  successMock,
  errorMock,
} = vi.hoisted(() => ({
  listUsersMock: vi.fn(),
  listRolesMock: vi.fn(),
  listPermissionsMock: vi.fn(),
  listAuditLogsMock: vi.fn(),
  checkUsernameMock: vi.fn(),
  successMock: vi.fn(),
  errorMock: vi.fn(),
}));

vi.mock('../api', () => ({
  adminUsersApi: {
    list: listUsersMock,
    checkUsername: checkUsernameMock,
    updateUsername: vi.fn(),
    batchManageRoles: vi.fn(),
    forcePasswordExpire: vi.fn(),
  },
  auditLogsApi: {
    list: listAuditLogsMock,
  },
  authApi: {
    changePassword: vi.fn(),
  },
  permissionsApi: {
    list: listPermissionsMock,
  },
  rolesApi: {
    list: listRolesMock,
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    assignPermissions: vi.fn(),
  },
  hasPermission: () => true,
  useAuthStore: (selector: (state: { user: unknown }) => unknown) =>
    selector({
      user: {
        id: 1,
        username: 'root',
        email: 'root@example.com',
        status: 'active',
        is_superuser: true,
        roles: [{ id: 1, name: 'Administrator', code: 'admin' }],
        permissions: [{ id: 1, name: '用户管理菜单', code: 'menu:system:user-management' }],
      },
    }),
}));

vi.mock('../feedback', () => ({
  appMessage: {
    success: successMock,
    error: errorMock,
  },
}));

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0 },
      mutations: { retry: false },
    },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <UserManagementPage />
    </QueryClientProvider>,
  );
}

describe('UserManagementPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    listUsersMock.mockResolvedValue({
      items: [
        {
          id: 2,
          username: 'alice',
          email: 'alice@example.com',
          status: 'active',
          is_superuser: false,
          roles: [{ id: 2, name: '运营', code: 'ops' }],
          permissions: [],
          security_policy: { must_change_password: false, password_version: 1 },
        },
      ],
      total: 1,
      page: 1,
      page_size: 100,
    });
    listRolesMock.mockResolvedValue([
      { id: 1, name: 'Administrator', code: 'admin', permissions: [], user_count: 1, is_system: true },
      { id: 2, name: '运营', code: 'ops', permissions: [], user_count: 1, is_system: false },
    ]);
    listPermissionsMock.mockResolvedValue([
      { id: 1, name: '用户管理菜单', code: 'menu:system:user-management', resource_type: 'menu', module: 'system' },
    ]);
    listAuditLogsMock.mockResolvedValue([]);
    checkUsernameMock.mockResolvedValue({ available: false, suggestion: 'alice_1' });
  });

  it('加载用户列表与角色列表', async () => {
    renderPage();

    expect(await screen.findByText('用户管理')).toBeInTheDocument();
    expect(await screen.findByText('alice')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('tab', { name: '角色权限' }));
    expect(await screen.findByText('Administrator')).toBeInTheDocument();
  });

  it('校验用户名唯一性提示', async () => {
    renderPage();
    await screen.findByText('alice');

    await userEvent.click(screen.getByRole('button', { name: '修改用户名' }));
    const input = screen.getByPlaceholderText('请输入新用户名');
    await userEvent.clear(input);
    await userEvent.type(input, 'alice');
    await userEvent.tab();

    await waitFor(() => {
      expect(checkUsernameMock).toHaveBeenCalled();
    });
    expect(await screen.findByText(/用户名已存在/)).toBeInTheDocument();
  });
});
