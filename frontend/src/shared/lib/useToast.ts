import { useToastStore } from "@/shared/model/toast.store";

export const useToast = () => {
  const { addToast } = useToastStore();

  const success = (title: string, message: string, duration?: number) => {
    addToast({ type: "success", title, message, duration });
  };

  const error = (
    title: string,
    message: string,
    duration?: number,
    onRetry?: () => void,
  ) => {
    addToast({ type: "error", title, message, duration, onRetry });
  };

  const info = (title: string, message: string, duration?: number) => {
    addToast({ type: "info", title, message, duration });
  };

  const warning = (title: string, message: string, duration?: number) => {
    addToast({ type: "warning", title, message, duration });
  };

  return {
    success,
    error,
    info,
    warning,
    add: addToast,
  };
};
