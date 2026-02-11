import { ref } from "vue";

export type ToastType = "error" | "warning" | "info" | "success";

export type ToastOptions = {
  id: number;
  type: ToastType;
  title: string;
  message: string;
  duration?: number;
  onRetry?: () => void;
};

const toasts = ref<ToastOptions[]>([]);

const removeToast = (id: number) => {
  toasts.value = toasts.value.filter((t) => t.id !== id);
};

const addToast = (toast: Omit<ToastOptions, "id">) => {
  const id = Date.now();
  const duration = toast.duration ?? 5000;

  toasts.value.push({ ...toast, id, duration });

  if (duration > 0) {
    setTimeout(() => removeToast(id), duration);
  }
};

export const useToastStore = () => {
  return {
    toasts,
    addToast,
    removeToast,
  };
};
