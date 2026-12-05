import api from './client';

export interface DriverProfile {
  license_no?: string;
  license_class?: string;
  license_expiry?: string;
}

export interface User {
  user_id: string;
  name: string;
  email: string;
  phone?: string;
  role: string;
  status: string;
  last_login_at?: string;
  created_at: string;
  driver_profile?: DriverProfile;
}

export interface UserListResponse {
  total: number;
  users: User[];
}

export interface UserUpdateRequest {
  name?: string;
  phone?: string;
  role_name?: string;
  status?: string;
  license_no?: string;
  license_class?: string;
  license_expiry?: string;
}

export const getUsers = async (params?: {
  role_name?: string;
  status?: string;
  search?: string;
  skip?: number;
  limit?: number;
}) => {
  const { data } = await api.get<UserListResponse>('/users', { params });
  return data;
};

export const getUserById = async (id: string) => {
  const { data } = await api.get<User>(`/users/${id}`);
  return data;
};

export const updateUser = async (id: string, payload: UserUpdateRequest) => {
  const { data } = await api.patch<User>(`/users/${id}`, payload);
  return data;
};
