import api from './client';

export const register = async (payload: any) => {
  const { data } = await api.post('/auth/register', payload);
  return data;
};

export const login = async (payload: any) => {
  const { data } = await api.post('/auth/login', payload);
  return data;
};
