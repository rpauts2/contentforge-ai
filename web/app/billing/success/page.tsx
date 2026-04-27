"use client";

import Link from "next/link";
import { useEffect } from "react";

import { useAuth } from "@/lib/auth-context";

export default function BillingSuccessPage() {
  const { refresh } = useAuth();
  useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <div>
      <h2>Спасибо за апгрейд!</h2>
      <p>
        Если статус всё ещё «free» в шапке — обнови страницу через несколько секунд (Stripe
        webhook догонит).
      </p>
      <p>
        <Link href="/">К дашборду</Link>
      </p>
    </div>
  );
}
