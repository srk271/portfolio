import { Compass } from "lucide-react";
import { ButtonLink } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";

export default function NotFoundPage() {
  return (
    <Card>
      <EmptyState
        icon={<Compass className="size-5" aria-hidden="true" />}
        title="Page not found"
        description="The page you're looking for doesn't exist or has moved."
        action={
          <ButtonLink to="/" variant="primary">
            Back to Overview
          </ButtonLink>
        }
      />
    </Card>
  );
}
