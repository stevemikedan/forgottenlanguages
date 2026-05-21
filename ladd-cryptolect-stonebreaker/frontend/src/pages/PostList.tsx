import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getPosts, type PostListItem } from '../api';

export default function PostList() {
  const [posts, setPosts] = useState<PostListItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getPosts(0, 200).then(setPosts).catch(() => {}).finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="text-gray-500">Loading posts...</p>;
  if (posts.length === 0) return (
    <div className="text-center py-12">
      <p className="text-gray-500 mb-4">No posts ingested yet.</p>
      <Link to="/" className="text-amber-400 hover:text-amber-300 text-sm">
        Go to Dashboard to start ingestion
      </Link>
    </div>
  );

  return (
    <div>
      <h2 className="text-2xl font-bold text-amber-400 mb-6">Posts ({posts.length})</h2>
      <div className="space-y-2">
        {posts.map((post) => (
          <Link
            key={post.id}
            to={`/posts/${post.id}`}
            className="block bg-gray-900 border border-gray-800 rounded-lg p-4 hover:border-gray-700 transition"
          >
            <div className="flex items-center justify-between">
              <div className="flex-1 min-w-0">
                <h3 className="text-sm font-medium text-gray-200 truncate">
                  {post.title || 'Untitled'}
                </h3>
                <p className="text-xs text-gray-500 mt-1">
                  {post.date || 'No date'} &middot; {post.conlang_sections ?? 0} conlang sections
                </p>
              </div>
              <div className="ml-4 flex items-center gap-3">
                {post.decode_progress != null && (
                  <div className="w-24">
                    <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-amber-500 rounded-full transition-all"
                        style={{ width: `${post.decode_progress * 100}%` }}
                      />
                    </div>
                    <p className="text-[10px] text-gray-500 mt-0.5 text-right">
                      {(post.decode_progress * 100).toFixed(0)}% decoded
                    </p>
                  </div>
                )}
                <span className="text-gray-600 text-sm">&rarr;</span>
              </div>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
