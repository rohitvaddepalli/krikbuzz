export interface User {
  id: string;
  email: string;
  name: string;
  role: "fan" | "admin";
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface ScoreSnapshot {
  runs: number;
  wickets: number;
  legal_balls: number;
  overs: string;
  run_rate: number;
}

export interface MatchSummary {
  id: string;
  title: string;
  team_a: string;
  team_b: string;
  batting_team: string;
  bowling_team: string;
  status: "scheduled" | "live" | "completed" | "paused";
  current_innings: number;
  overs_per_innings: number;
  total_runs: number;
  wickets: number;
  legal_balls: number;
  overs: string;
  run_rate: number;
  target: number | null;
  required_runs: number | null;
  balls_remaining: number | null;
  required_run_rate: number | null;
  current_batter_a: string | null;
  current_batter_b: string | null;
  striker_index: number;
  current_bowler: string | null;
  result_summary: string | null;
  last_seq: number;
  cycle_number: number;
  simulated: boolean;
  updated_at: string;
}

export interface BallEvent {
  type: "ball";
  match_id: string;
  seq: number;
  innings: number;
  over_number: number;
  delivery_number: number;
  batter_name: string;
  bowler_name: string;
  runs_batter: number;
  extras: number;
  extra_type: string | null;
  total_runs: number;
  is_legal: boolean;
  wicket: boolean;
  dismissal_type: string | null;
  fielder_name: string | null;
  token: string;
  commentary: string | null;
  score: ScoreSnapshot;
  match_state?: {
    status: MatchSummary["status"];
    current_innings: number;
    target: number | null;
    current_batter_a: string | null;
    current_batter_b: string | null;
    striker_index: number;
    current_bowler: string | null;
    result_summary: string | null;
  };
  created_at: string;
}

export interface CommentaryEvent {
  type: "commentary";
  match_id: string;
  seq: number;
  text: string;
  source?: string;
}

export interface ChatUserRef {
  id: string;
  name: string;
}

export interface ChatMessageItem {
  id: string;
  match_id: string;
  user: ChatUserRef;
  text: string;
  created_at: string;
}

export interface ChatEvent {
  type: "chat_message";
  message: ChatMessageItem;
}

export interface PredictionSettledEvent {
  type: "prediction_settled";
  match_id: string;
  innings: number;
  over_number: number;
  actual_runs: number;
  actual_bucket: string;
  settled_count: number;
}

export type SocketEvent =
  | BallEvent
  | CommentaryEvent
  | ChatEvent
  | PredictionSettledEvent;

export type PredictionBucket = "0-5" | "6-10" | "11+";

export interface PredictionItem {
  id: string;
  match_id: string;
  innings: number;
  over: number;
  bucket: PredictionBucket;
  points: number | null;
  status: "submitted" | "settled";
  created_at: string;
}

export interface MyPredictionsResponse {
  match_id: string;
  target_innings: number;
  target_over: number;
  predictions: PredictionItem[];
}

export interface LeaderboardEntry {
  rank: number;
  user_id: string;
  name: string;
  points: number;
  correct_predictions: number;
}
