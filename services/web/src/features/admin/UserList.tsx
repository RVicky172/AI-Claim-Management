import { UserPlus } from "lucide-react";
import type { Api } from "../../api";
import { Button } from "../../components/ui/button";
import { Card, CardContent } from "../../components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "../../components/ui/table";
import { moment, Page } from "../../parts";
import { Link } from "../../router";
import { inWords } from "./access";
import { ListEnd } from "./ListEnd";
import { usePages } from "./use-pages";

/** Everybody who can sign in. */
export function UserList({ api }: { api: Api }) {
  const pages = usePages(api.listUsers);
  return (
    <Page
      title="Users"
      description="Everybody who can sign in, and what they may do."
      actions={
        <Button asChild>
          <Link href="/admin/users/new">
            <UserPlus aria-hidden="true" />
            New user
          </Link>
        </Button>
      }
    >
      {pages.items && pages.items.length > 0 && (
        <Card>
          <CardContent>
            <Table aria-label="Users">
              <TableHeader>
                <TableRow>
                  <TableHead>Email</TableHead>
                  <TableHead>Access</TableHead>
                  <TableHead>Last sign-in</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {pages.items.map((user) => (
                  <TableRow key={user.user_id}>
                    <TableCell className="[overflow-wrap:anywhere]">
                      <Link href={`/admin/users/${encodeURIComponent(user.user_id)}`}>
                        {user.email ?? user.user_id}
                      </Link>
                    </TableCell>
                    <TableCell>{inWords(user)}</TableCell>
                    <TableCell>
                      {user.last_sign_in_at ? moment(user.last_sign_in_at) : "Never"}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
      <ListEnd pages={pages} />
    </Page>
  );
}
