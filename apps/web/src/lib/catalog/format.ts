const krw = new Intl.NumberFormat("ko-KR", { style: "currency", currency: "KRW" });

export const formatKrw = (won: number) => krw.format(won);
