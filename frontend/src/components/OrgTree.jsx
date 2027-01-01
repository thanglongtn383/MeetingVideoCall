import { useState } from "react";
import { Building2, ChevronDown, ChevronRight, Folder } from "lucide-react";

function TreeNode({ node, depth, selectedId, onSelect }) {
  const [open, setOpen] = useState(depth < 1);
  const hasChildren = node.children.length > 0;
  const Icon = node.kind === "org" ? Building2 : Folder;
  const selected = selectedId === node.id;

  return (
    <li>
      <div className={selected ? "tree-row selected" : "tree-row"} style={{ paddingLeft: 6 + depth * 16 }}>
        {hasChildren ? (
          <button type="button" className="tree-toggle" onClick={() => setOpen(!open)} aria-label={open ? "Thu gọn" : "Mở rộng"}>
            {open ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
          </button>
        ) : (
          <span className="tree-spacer" />
        )}
        <button type="button" className="tree-label" onClick={() => onSelect(node.id)}>
          <Icon size={16} />
          <span className="tree-name">{node.name}</span>
          <span className="tree-count">{node.member_count}</span>
        </button>
      </div>
      {hasChildren && open && (
        <ul className="tree">
          {node.children.map((child) => (
            <TreeNode key={child.id} node={child} depth={depth + 1} selectedId={selectedId} onSelect={onSelect} />
          ))}
        </ul>
      )}
    </li>
  );
}

export default function OrgTree({ nodes, selectedId, onSelect, allLabel = "Tất cả đơn vị" }) {
  return (
    <ul className="tree">
      <li>
        <div className={selectedId == null ? "tree-row selected" : "tree-row"} style={{ paddingLeft: 6 }}>
          <span className="tree-spacer" />
          <button type="button" className="tree-label" onClick={() => onSelect(null)}>
            <span className="tree-name">{allLabel}</span>
          </button>
        </div>
      </li>
      {nodes.map((node) => (
        <TreeNode key={node.id} node={node} depth={0} selectedId={selectedId} onSelect={onSelect} />
      ))}
    </ul>
  );
}
