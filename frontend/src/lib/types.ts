export type Role = "CUSTOMER" | "ADMIN";
export type BookingStatus = "PENDING" | "CONFIRMED" | "IN_PROGRESS" | "COMPLETED" | "CANCELLED";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface Service {
  id: number;
  name: string;
  description: string;
  category: string;
  price: number;
  duration_minutes: number;
  capacity: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Booking {
  id: number;
  status: BookingStatus;
  scheduled_at: string;
  contact_phone: string;
  address: string;
  notes: string | null;
  total_price: number;
  cancellation_reason: string | null;
  created_at: string;
  updated_at: string;
  service: Service;
  user: User;
  allowed_transitions: BookingStatus[];
  can_cancel: boolean;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

export interface SlotAvailability {
  scheduled_at: string;
  booked: number;
  capacity: number;
  available: number;
}

export interface BookingSummary {
  by_status: Record<BookingStatus, number>;
  upcoming: number;
  next: Booking | null;
}

export interface DashboardStats {
  total_bookings: number;
  by_status: Record<BookingStatus, number>;
  total_customers: number;
  active_services: number;
  revenue: number;
  upcoming_bookings: number;
}
