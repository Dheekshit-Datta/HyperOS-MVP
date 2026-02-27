export {};

declare global {
  interface Window {
    hyperOS?: {
      hideWindow: () => void;
      setClickThrough: (enabled: boolean) => void;
    };
  }
}
