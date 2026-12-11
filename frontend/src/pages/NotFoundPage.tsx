import { Link } from "react-router-dom";

export default function NotFoundPage() {
  return (
    <div className="fullscreen-message">
      <span className="eyebrow">404</span>
      <h1>Sahifa topilmadi</h1>
      <p>So'ralgan sahifa mavjud emas yoki ko'chirilgan bo'lishi mumkin.</p>
      <Link to="/" className="btn btn--primary">
        Bosh sahifaga qaytish
      </Link>
    </div>
  );
}
