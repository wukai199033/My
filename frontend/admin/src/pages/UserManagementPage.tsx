import { useMemo, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  Descriptions,
  Divider,
  Form,
  Input,
  Modal,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Typography,
} from 'antd';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import dayjs from 'dayjs';
import {
  adminUsersApi,
  auditLogsApi,
  authApi,
  hasPermission,
  permissionsApi,
  rolesApi,
  useAuthStore,
  type AuditLogEntry,
  type Permission,
  type RoleDetail,
  type UserProfile,
} from '../api';
import { appMessage } from '../feedback';

type BatchRoleAction = 'bind' | 'unbind' | 'replace';

function PasswordPolicyTag({ user }: { user: UserProfile }) {
  const security = user.security_policy;
  if (!security) {
    return <Tag>未设置</Tag>;
  }
  if (security.must_change_password) {
    return <Tag color="red">已强制过期</Tag>;
  }
  if (security.password_expires_at && dayjs(security.password_expires_at).isBefore(dayjs())) {
    return <Tag color="orange">已过期</Tag>;
  }
  return <Tag color="green">正常</Tag>;
}

function groupPermissions(items: Permission[]) {
  const groups = new Map<string, Permission[]>();
  items.forEach((item) => {
    const key = `${item.resource_type || 'api'}:${item.module || 'system'}`;
    const list = groups.get(key) || [];
    list.push(item);
    groups.set(key, list);
  });
  return Array.from(groups.entries()).map(([key, permissions]) => ({
    label: key,
    options: permissions.map((permission) => ({
      label: `${permission.name} (${permission.code})`,
      value: permission.code,
    })),
  }));
}

export default function UserManagementPage() {
  const queryClient = useQueryClient();
  const currentUser = useAuthStore((state) => state.user);
  const can = (permissionCode: string) => hasPermission(currentUser, permissionCode);
  const [selectedUserIds, setSelectedUserIds] = useState<React.Key[]>([]);
  const [usernameModal, setUsernameModal] = useState<{ open: boolean; user: UserProfile | null }>({ open: false, user: null });
  const [batchRoleModal, setBatchRoleModal] = useState<{ open: boolean; action: BatchRoleAction }>({ open: false, action: 'bind' });
  const [roleModal, setRoleModal] = useState<{ open: boolean; role: RoleDetail | null }>({ open: false, role: null });
  const [permissionModal, setPermissionModal] = useState<{ open: boolean; role: RoleDetail | null }>({ open: false, role: null });
  const [usernameForm] = Form.useForm<{ username: string; reason?: string }>();
  const [batchRoleForm] = Form.useForm<{ roleIds: number[]; reason?: string }>();
  const [roleForm] = Form.useForm<{ name: string; code: string; description?: string }>();
  const [permissionForm] = Form.useForm<{ permissionCodes: string[]; reason?: string }>();
  const [passwordForm] = Form.useForm<{ current_password: string; new_password: string; confirm_password: string }>();
  const [usernameCheck, setUsernameCheck] = useState<{ status?: 'success' | 'error'; help?: string }>({});

  const usersQuery = useQuery({
    queryKey: ['admin-users'],
    queryFn: () => adminUsersApi.list({ page: 1, page_size: 100 }),
  });
  const rolesQuery = useQuery({
    queryKey: ['admin-roles'],
    queryFn: rolesApi.list,
  });
  const permissionsQuery = useQuery({
    queryKey: ['admin-permissions'],
    queryFn: () => permissionsApi.list(),
  });
  const auditLogsQuery = useQuery({
    queryKey: ['admin-audit-logs'],
    queryFn: () => auditLogsApi.list({ limit: 100 }),
  });

  const groupedPermissions = useMemo(() => groupPermissions(permissionsQuery.data || []), [permissionsQuery.data]);

  const refreshAll = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ['admin-users'] }),
      queryClient.invalidateQueries({ queryKey: ['admin-roles'] }),
      queryClient.invalidateQueries({ queryKey: ['admin-audit-logs'] }),
      queryClient.invalidateQueries({ queryKey: ['auth', 'me'] }),
    ]);
  };

  const updateUsernameMutation = useMutation({
    mutationFn: ({ userId, username, reason }: { userId: number; username: string; reason?: string }) =>
      adminUsersApi.updateUsername(userId, { username, reason }),
    onSuccess: async () => {
      appMessage.success('用户名已更新');
      setUsernameModal({ open: false, user: null });
      usernameForm.resetFields();
      setUsernameCheck({});
      await refreshAll();
    },
  });

  const batchRoleMutation = useMutation({
    mutationFn: adminUsersApi.batchManageRoles,
    onSuccess: async (data) => {
      appMessage.success(`已完成 ${data.affected_count} 个用户的角色操作`);
      setBatchRoleModal({ open: false, action: 'bind' });
      batchRoleForm.resetFields();
      setSelectedUserIds([]);
      await refreshAll();
    },
  });

  const forceExpireMutation = useMutation({
    mutationFn: ({ userId, reason }: { userId: number; reason?: string }) => adminUsersApi.forcePasswordExpire(userId, reason),
    onSuccess: async () => {
      appMessage.success('已强制密码过期');
      await refreshAll();
    },
  });

  const createRoleMutation = useMutation({
    mutationFn: rolesApi.create,
    onSuccess: async () => {
      appMessage.success('角色已创建');
      setRoleModal({ open: false, role: null });
      roleForm.resetFields();
      await refreshAll();
    },
  });

  const updateRoleMutation = useMutation({
    mutationFn: ({ roleId, payload }: { roleId: number; payload: { name: string; code: string; description?: string } }) =>
      rolesApi.update(roleId, payload),
    onSuccess: async () => {
      appMessage.success('角色已更新');
      setRoleModal({ open: false, role: null });
      roleForm.resetFields();
      await refreshAll();
    },
  });

  const deleteRoleMutation = useMutation({
    mutationFn: rolesApi.remove,
    onSuccess: async () => {
      appMessage.success('角色已删除');
      await refreshAll();
    },
  });

  const assignPermissionsMutation = useMutation({
    mutationFn: ({ roleId, permissionCodes, reason }: { roleId: number; permissionCodes: string[]; reason?: string }) =>
      rolesApi.assignPermissions(roleId, permissionCodes, reason),
    onSuccess: async () => {
      appMessage.success('角色权限已更新');
      setPermissionModal({ open: false, role: null });
      permissionForm.resetFields();
      await refreshAll();
    },
  });

  const changePasswordMutation = useMutation({
    mutationFn: authApi.changePassword,
    onSuccess: async () => {
      appMessage.success('密码已更新');
      passwordForm.resetFields();
      await refreshAll();
    },
  });

  const handleUsernameBlur = async () => {
    const value = usernameForm.getFieldValue('username')?.trim();
    const user = usernameModal.user;
    if (!value || !user) {
      setUsernameCheck({});
      return;
    }
    try {
      const result = await adminUsersApi.checkUsername(value, user.id);
      if (result.available) {
        setUsernameCheck({ status: 'success', help: '该用户名可用' });
      } else {
        setUsernameCheck({ status: 'error', help: result.suggestion ? `用户名已存在，建议：${result.suggestion}` : '用户名已存在' });
      }
    } catch {
      setUsernameCheck({});
    }
  };

  const submitUsernameChange = async () => {
    const values = await usernameForm.validateFields();
    if (!usernameModal.user) {
      return;
    }
    const availability = await adminUsersApi.checkUsername(values.username.trim(), usernameModal.user.id);
    if (!availability.available) {
      setUsernameCheck({ status: 'error', help: availability.suggestion ? `用户名已存在，建议：${availability.suggestion}` : '用户名已存在' });
      return;
    }
    Modal.confirm({
      title: '确认修改用户名？',
      content: '该操作会记录操作人、时间、IP 和变更前后值。',
      onOk: () => updateUsernameMutation.mutate({ userId: usernameModal.user!.id, username: values.username.trim(), reason: values.reason }),
    });
  };

  const submitBatchRoleAction = async () => {
    const values = await batchRoleForm.validateFields();
    Modal.confirm({
      title: '确认执行批量角色操作？',
      content: `将对 ${selectedUserIds.length} 个用户执行${batchRoleModal.action === 'bind' ? '绑定' : batchRoleModal.action === 'unbind' ? '解绑' : '替换'}角色操作。`,
      onOk: () =>
        batchRoleMutation.mutate({
          user_ids: selectedUserIds.map(Number),
          role_ids: values.roleIds,
          action: batchRoleModal.action,
          reason: values.reason,
        }),
    });
  };

  const submitRole = async () => {
    const values = await roleForm.validateFields();
    Modal.confirm({
      title: roleModal.role ? '确认更新角色？' : '确认创建角色？',
      content: '角色变更会立即影响权限计算，并记录审计日志。',
      onOk: () =>
        roleModal.role
          ? updateRoleMutation.mutate({ roleId: roleModal.role.id, payload: values })
          : createRoleMutation.mutate(values),
    });
  };

  const submitRolePermissions = async () => {
    const values = await permissionForm.validateFields();
    if (!permissionModal.role) {
      return;
    }
    Modal.confirm({
      title: '确认更新角色权限？',
      content: '菜单、按钮与接口级权限都会被整体替换，并写入审计日志。',
      onOk: () =>
        assignPermissionsMutation.mutate({
          roleId: permissionModal.role!.id,
          permissionCodes: values.permissionCodes,
          reason: values.reason,
        }),
    });
  };

  const submitPasswordChange = async () => {
    const values = await passwordForm.validateFields();
    Modal.confirm({
      title: '确认修改当前账号密码？',
      content: '修改后会重新计算密码过期时间并写入审计日志。',
      onOk: () => changePasswordMutation.mutate(values),
    });
  };

  const userColumns = [
    {
      title: '用户',
      key: 'user',
      render: (_: unknown, record: UserProfile) => (
        <Space direction="vertical" size={0}>
          <Typography.Text strong>{record.username}</Typography.Text>
          <Typography.Text type="secondary">{record.email}</Typography.Text>
        </Space>
      ),
    },
    {
      title: '角色',
      key: 'roles',
      render: (_: unknown, record: UserProfile) => (
        <Space wrap>
          {record.roles.map((role) => (
            <Tag key={role.id}>{role.name}</Tag>
          ))}
        </Space>
      ),
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (value: string, record: UserProfile) => (
        <Space wrap>
          <Tag color={value === 'active' ? 'green' : 'default'}>{value === 'active' ? '启用' : value}</Tag>
          {record.is_superuser ? <Tag color="gold">超级管理员</Tag> : null}
        </Space>
      ),
    },
    {
      title: '密码策略',
      key: 'security',
      render: (_: unknown, record: UserProfile) => <PasswordPolicyTag user={record} />,
    },
    {
      title: '最近登录',
      dataIndex: 'last_login_at',
      key: 'last_login_at',
      render: (value?: string | null) => (value ? dayjs(value).format('YYYY-MM-DD HH:mm:ss') : '-'),
    },
    {
      title: '操作',
      key: 'actions',
      render: (_: unknown, record: UserProfile) => (
        <Space wrap>
          {can('button:user:update-username') ? (
            <Button
              size="small"
              onClick={() => {
                setUsernameModal({ open: true, user: record });
                usernameForm.setFieldsValue({ username: record.username, reason: '' });
                setUsernameCheck({});
              }}
            >
              修改用户名
            </Button>
          ) : null}
          {can('user:assign_role') ? (
            <Button
              size="small"
              onClick={() => {
                setSelectedUserIds([record.id]);
                setBatchRoleModal({ open: true, action: 'replace' });
                batchRoleForm.setFieldsValue({ roleIds: record.roles.map((role) => role.id), reason: '' });
              }}
            >
              配置角色
            </Button>
          ) : null}
          {can('button:user:force-password-expire') ? (
            <Button
              size="small"
              danger
              onClick={() =>
                Modal.confirm({
                  title: '确认强制该用户密码立即过期？',
                  content: '用户下次进入系统时需先完成密码更新。',
                  onOk: () => forceExpireMutation.mutate({ userId: record.id, reason: '管理端强制过期' }),
                })
              }
            >
              强制密码过期
            </Button>
          ) : null}
        </Space>
      ),
    },
  ];

  const roleColumns = [
    { title: '角色名称', dataIndex: 'name', key: 'name' },
    { title: '角色编码', dataIndex: 'code', key: 'code' },
    {
      title: '权限数',
      key: 'permission_count',
      render: (_: unknown, record: RoleDetail) => record.permissions.length,
    },
    { title: '用户数', dataIndex: 'user_count', key: 'user_count' },
    {
      title: '操作',
      key: 'actions',
      render: (_: unknown, record: RoleDetail) => (
        <Space wrap>
          {can('button:role:update') ? (
            <Button
              size="small"
              disabled={record.is_system}
              onClick={() => {
                setRoleModal({ open: true, role: record });
                roleForm.setFieldsValue({ name: record.name, code: record.code, description: record.description || '' });
              }}
            >
              编辑
            </Button>
          ) : null}
          {can('button:role:assign-permissions') ? (
            <Button
              size="small"
              onClick={() => {
                setPermissionModal({ open: true, role: record });
                permissionForm.setFieldsValue({ permissionCodes: record.permissions.map((item) => item.code), reason: '' });
              }}
            >
              分配权限
            </Button>
          ) : null}
          {can('button:role:delete') ? (
            <Button
              size="small"
              danger
              disabled={record.is_system}
              onClick={() =>
                Modal.confirm({
                  title: '确认删除该角色？',
                  content: '仅未绑定用户的非系统角色可以删除。',
                  onOk: () => deleteRoleMutation.mutate(record.id),
                })
              }
            >
              删除
            </Button>
          ) : null}
        </Space>
      ),
    },
  ];

  const auditColumns = [
    { title: '时间', dataIndex: 'created_at', key: 'created_at', render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm:ss') },
    { title: '操作人', dataIndex: 'actor_username', key: 'actor_username', render: (value?: string | null) => value || '-' },
    { title: '动作', dataIndex: 'action', key: 'action' },
    { title: '目标', key: 'target', render: (_: unknown, record: AuditLogEntry) => `${record.target_type}:${record.target_id || '-'}` },
    { title: 'IP', dataIndex: 'ip_address', key: 'ip_address', render: (value?: string | null) => value || '-' },
    { title: '原因', dataIndex: 'reason', key: 'reason', render: (value?: string | null) => value || '-' },
  ];

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Card>
        <Typography.Title level={3} style={{ marginTop: 0 }}>
          用户管理
        </Typography.Title>
        <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
          该模块仅向超级管理员开放。所有变更操作均会记录操作人、时间、IP 和审计明细，后端接口会再次校验身份与权限。
        </Typography.Paragraph>
      </Card>

      {!currentUser?.is_superuser ? (
        <Alert type="error" message="当前账号不是超级管理员，无法继续使用用户管理模块。" />
      ) : null}

      <Tabs
        items={[
          {
            key: 'users',
            label: '用户列表',
            children: (
              <Card
                extra={
                  <Space wrap>
                    {can('button:user:batch-bind-roles') ? (
                      <Button
                        disabled={!selectedUserIds.length}
                        onClick={() => {
                          setBatchRoleModal({ open: true, action: 'bind' });
                          batchRoleForm.resetFields();
                        }}
                      >
                        批量绑定角色
                      </Button>
                    ) : null}
                    {can('button:user:batch-unbind-roles') ? (
                      <Button
                        disabled={!selectedUserIds.length}
                        onClick={() => {
                          setBatchRoleModal({ open: true, action: 'unbind' });
                          batchRoleForm.resetFields();
                        }}
                      >
                        批量解绑角色
                      </Button>
                    ) : null}
                  </Space>
                }
              >
                <Table<UserProfile>
                  rowKey="id"
                  loading={usersQuery.isLoading}
                  dataSource={usersQuery.data?.items || []}
                  columns={userColumns}
                  rowSelection={{
                    selectedRowKeys: selectedUserIds,
                    onChange: setSelectedUserIds,
                  }}
                  pagination={false}
                />
              </Card>
            ),
          },
          {
            key: 'roles',
            label: '角色权限',
            children: (
              <Card
                extra={
                  can('button:role:create') ? (
                    <Button
                      type="primary"
                      onClick={() => {
                        setRoleModal({ open: true, role: null });
                        roleForm.resetFields();
                      }}
                    >
                      新建角色
                    </Button>
                  ) : null
                }
              >
                <Table<RoleDetail> rowKey="id" loading={rolesQuery.isLoading} dataSource={rolesQuery.data || []} columns={roleColumns} pagination={false} />
              </Card>
            ),
          },
          {
            key: 'audit',
            label: '审计日志',
            children: (
              <Card>
                <Table<AuditLogEntry> rowKey="id" loading={auditLogsQuery.isLoading} dataSource={auditLogsQuery.data || []} columns={auditColumns} pagination={false} />
              </Card>
            ),
          },
          {
            key: 'password',
            label: '我的密码',
            children: (
              <Card>
                <Descriptions column={1} bordered size="small" style={{ marginBottom: 24 }}>
                  <Descriptions.Item label="账号">{currentUser?.username || '-'}</Descriptions.Item>
                  <Descriptions.Item label="当前角色">{currentUser?.roles.map((role) => role.name).join('、') || '-'}</Descriptions.Item>
                  <Descriptions.Item label="密码状态">
                    {currentUser ? <PasswordPolicyTag user={currentUser} /> : '-'}
                  </Descriptions.Item>
                </Descriptions>
                <Form form={passwordForm} layout="vertical">
                  <Form.Item name="current_password" label="原密码" rules={[{ required: true, message: '请输入原密码' }]}>
                    <Input.Password placeholder="请输入原密码" />
                  </Form.Item>
                  <Form.Item
                    name="new_password"
                    label="新密码"
                    rules={[
                      { required: true, message: '请输入新密码' },
                      { min: 8, message: '新密码至少 8 位' },
                      {
                        validator: async (_, value) => {
                          if (!value) return;
                          const checks = [/[A-Z]/, /[a-z]/, /\d/, /[^A-Za-z0-9]/];
                          if (checks.filter((pattern) => pattern.test(value)).length < 3) {
                            throw new Error('新密码需至少包含大写字母、小写字母、数字、符号中的三类，建议四类都包含');
                          }
                        },
                      },
                    ]}
                  >
                    <Input.Password placeholder="至少 8 位，建议包含大小写字母、数字、符号" />
                  </Form.Item>
                  <Form.Item
                    name="confirm_password"
                    label="确认新密码"
                    dependencies={['new_password']}
                    rules={[
                      { required: true, message: '请再次输入新密码' },
                      ({ getFieldValue }) => ({
                        validator(_, value) {
                          if (!value || getFieldValue('new_password') === value) {
                            return Promise.resolve();
                          }
                          return Promise.reject(new Error('两次输入的新密码不一致'));
                        },
                      }),
                    ]}
                  >
                    <Input.Password placeholder="请再次输入新密码" />
                  </Form.Item>
                  <Button type="primary" loading={changePasswordMutation.isPending} onClick={submitPasswordChange}>
                    修改密码
                  </Button>
                </Form>
              </Card>
            ),
          },
        ]}
      />

      <Modal
        open={usernameModal.open}
        title={usernameModal.user ? `修改用户名：${usernameModal.user.username}` : '修改用户名'}
        forceRender
        onCancel={() => setUsernameModal({ open: false, user: null })}
        onOk={submitUsernameChange}
        confirmLoading={updateUsernameMutation.isPending}
      >
        <Form form={usernameForm} layout="vertical">
          <Form.Item
            name="username"
            label="新用户名"
            validateStatus={usernameCheck.status}
            help={usernameCheck.help}
            rules={[
              { required: true, message: '请输入新用户名' },
              { min: 3, max: 50, message: '用户名长度需在 3-50 位之间' },
              { pattern: /^[A-Za-z0-9_\-\u4e00-\u9fa5]+$/, message: '仅支持中文、字母、数字、下划线和中划线' },
            ]}
          >
            <Input placeholder="请输入新用户名" onBlur={() => void handleUsernameBlur()} />
          </Form.Item>
          <Form.Item name="reason" label="变更原因">
            <Input.TextArea rows={3} placeholder="请输入变更原因，便于审计追踪" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        open={batchRoleModal.open}
        title={batchRoleModal.action === 'bind' ? '批量绑定角色' : batchRoleModal.action === 'unbind' ? '批量解绑角色' : '替换角色'}
        forceRender
        onCancel={() => setBatchRoleModal({ open: false, action: 'bind' })}
        onOk={submitBatchRoleAction}
        confirmLoading={batchRoleMutation.isPending}
      >
        <Form form={batchRoleForm} layout="vertical">
          <Alert type="info" showIcon message={`当前已选 ${selectedUserIds.length} 个用户`} style={{ marginBottom: 16 }} />
          <Form.Item name="roleIds" label="目标角色" rules={[{ required: true, message: '请选择角色' }]}>
            <Select mode="multiple" options={(rolesQuery.data || []).map((role) => ({ label: role.name, value: role.id }))} placeholder="请选择角色" />
          </Form.Item>
          <Form.Item name="reason" label="操作原因">
            <Input.TextArea rows={3} placeholder="请输入批量操作原因" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        open={roleModal.open}
        title={roleModal.role ? '编辑角色' : '新建角色'}
        forceRender
        onCancel={() => setRoleModal({ open: false, role: null })}
        onOk={submitRole}
        confirmLoading={createRoleMutation.isPending || updateRoleMutation.isPending}
      >
        <Form form={roleForm} layout="vertical">
          <Form.Item name="name" label="角色名称" rules={[{ required: true, message: '请输入角色名称' }]}>
            <Input placeholder="例如：运营主管" />
          </Form.Item>
          <Form.Item
            name="code"
            label="角色编码"
            rules={[
              { required: true, message: '请输入角色编码' },
              { pattern: /^[a-zA-Z0-9:_-]+$/, message: '角色编码仅支持字母、数字、冒号、下划线和中划线' },
            ]}
          >
            <Input placeholder="例如：ops_manager" />
          </Form.Item>
          <Form.Item name="description" label="备注">
            <Input.TextArea rows={3} placeholder="请输入角色说明" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        open={permissionModal.open}
        title={permissionModal.role ? `配置角色权限：${permissionModal.role.name}` : '配置角色权限'}
        width={840}
        forceRender
        onCancel={() => setPermissionModal({ open: false, role: null })}
        onOk={submitRolePermissions}
        confirmLoading={assignPermissionsMutation.isPending}
      >
        <Form form={permissionForm} layout="vertical">
          <Form.Item name="permissionCodes" label="权限集合" rules={[{ required: true, message: '请至少选择一个权限' }]}>
            <Select
              mode="multiple"
              optionFilterProp="label"
              options={groupedPermissions}
              placeholder="请选择菜单、按钮和接口权限"
            />
          </Form.Item>
          <Form.Item name="reason" label="变更原因">
            <Input.TextArea rows={3} placeholder="请输入权限调整原因" />
          </Form.Item>
          <Divider />
          <Typography.Text type="secondary">接口权限会由后端再次鉴权；菜单与按钮权限由前端根据当前用户权限集合控制显隐。</Typography.Text>
        </Form>
      </Modal>
    </Space>
  );
}
