
# 用户管理 API 接口说明

## 1. 文档基本信息

- 文档名称：用户管理 API 接口说明
- 版本：V1.0
- 所属模块：用户管理模块
- 接口基础路径：/api/users

## 2. 获取用户信息

### 接口说明
根据用户 ID 获取用户详细信息。

### 请求方式
GET

### 请求地址
/api/users/{user_id}

### 请求参数

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| user_id | integer | 是 | 用户唯一标识 |

### 成功响应示例

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "user_id": 1001,
    "username": "zhangsan",
    "email": "zhangsan@example.com",
    "status": "active"
  }
}
```

### 错误说明

- 400：请求参数不合法。
- 404：用户不存在。
- 500：服务器内部错误。

## 3. 创建用户

### 接口说明
创建一个新的系统用户。

### 请求方式
POST

### 请求地址
/api/users

### 请求参数

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| username | string | 是 | 用户名 |
| email | string | 是 | 用户邮箱 |
| password | string | 是 | 用户密码 |

### 请求示例

```json
{
  "username": "lisi",
  "email": "lisi@example.com",
  "password": "Test123456"
}
```

### 成功响应

```json
{
  "code": 200,
  "message": "用户创建成功",
  "data": {
    "user_id": 1002,
    "username": "lisi"
  }
}
```

## 4. 更新用户状态

### 接口说明
启用或禁用指定用户。

### 请求方式
PATCH

### 请求地址
/api/users/{user_id}/status

### 请求参数

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| status | string | 是 | active 或 disabled |

### 注意事项

只有管理员可以修改用户状态。

## 5. 通用约定

- 请求和响应数据格式为 JSON。
- 字符编码为 UTF-8。
- 用户 ID 为整数。
- 所有接口发生异常时应返回明确的错误信息。
  