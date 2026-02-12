import { ArticleCategory } from "@/entities/article/model/types";

export interface NavItem {
  id: string;
  icon: string;
  label: string;
  to?: string;
  action?: () => void;
  isAuth?: boolean;
}

export interface FooterLink {
  label: string;
  href: string;
  category?: ArticleCategory;
}

export interface IconButtonProps {
  icon: string;
  label?: string;
  size?: "sm" | "md" | "lg";
  variant?: "ghost" | "solid" | "outline";
  disabled?: boolean;
  ariaLabel?: string;
}

export interface AvatarProps {
  src?: string;
  alt: string;
  size?: "sm" | "md" | "lg";
  fallback?: string;
}

export interface SSEMessageEvent {
  token?: string;
  sessionId?: number;
  totalTokens?: number;
  error?: string;
}

export type ToastType = "success" | "error" | "warning" | "info";

export interface Toast {
  id: string;
  type: ToastType;
  message: string;
  duration?: number;
}
