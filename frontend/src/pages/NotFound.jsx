import { Link } from "react-router-dom";
import { EmptyState } from "../components/ui";

export default function NotFound() {
  return (
    <div className="page">
      <EmptyState
        icon="🧭"
        title="Page not found"
        description="The page you are looking for does not exist or was moved."
        action={<Link to="/dashboard" className="btn btn-primary">Go to dashboard</Link>}
      />
    </div>
  );
}
