export function flattenTree(nodes, depth = 0, out = []) {
  for (const node of nodes) {
    out.push({ id: node.id, name: node.name, kind: node.kind, depth, member_count: node.member_count });
    if (node.children?.length) flattenTree(node.children, depth + 1, out);
  }
  return out;
}

export function buildTree(flat) {
  const byId = new Map();
  flat.forEach((unit) => byId.set(unit.id, { ...unit, children: [] }));
  const roots = [];
  byId.forEach((node) => {
    const parent = node.parent_id != null ? byId.get(node.parent_id) : null;
    if (parent) parent.children.push(node);
    else roots.push(node);
  });
  const sortByName = (a, b) => a.name.localeCompare(b.name, "vi");
  const sortAll = (nodes) => {
    nodes.sort(sortByName);
    nodes.forEach((n) => sortAll(n.children));
  };
  sortAll(roots);
  return roots;
}

export function descendantIds(flat, rootId) {
  const children = new Map();
  flat.forEach((u) => {
    if (u.parent_id != null) {
      if (!children.has(u.parent_id)) children.set(u.parent_id, []);
      children.get(u.parent_id).push(u.id);
    }
  });
  const found = new Set();
  const stack = [rootId];
  while (stack.length) {
    const current = stack.pop();
    if (found.has(current)) continue;
    found.add(current);
    (children.get(current) || []).forEach((id) => stack.push(id));
  }
  return found;
}

export function unitOptions(flat) {
  return flattenTree(buildTree(flat)).map((u) => ({
    ...u,
    label: `${"— ".repeat(u.depth)}${u.name}${u.kind === "org" ? " (cơ quan)" : ""}`,
  }));
}
