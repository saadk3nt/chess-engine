#include <iostream>

class Piece {
public:
    char symbol = '.';
};

class Board {
private:
    Piece squares[8][8];

public:
    void setup() {
        char blackBackRank[8] = {'r', 'n', 'b', 'q', 'k', 'b', 'n', 'r'};
        char whiteBackRank[8] = {'R', 'N', 'B', 'Q', 'K', 'B', 'N', 'R'};

        for (int column = 0; column < 8; column++) {
            squares[0][column].symbol = blackBackRank[column];
            squares[1][column].symbol = 'p';
            squares[6][column].symbol = 'P';
            squares[7][column].symbol = whiteBackRank[column];
        }
    }

    bool movePiece(char fromFile, int fromRank, char toFile, int toRank) {
        if (fromFile < 'a' || fromFile > 'h' ||
            toFile < 'a' || toFile > 'h' ||
            fromRank < 1 || fromRank > 8 ||
            toRank < 1 || toRank > 8) {
            return false;
        }

        int fromRow = 8 - fromRank;
        int fromColumn = fromFile - 'a';
        int toRow = 8 - toRank;
        int toColumn = toFile - 'a';

        char movingSymbol = squares[fromRow][fromColumn].symbol;
        char targetSymbol = squares[toRow][toColumn].symbol;

        // For now, only pawns can move.
        if (movingSymbol != 'P' && movingSymbol != 'p') {
            return false;
        }

        bool isWhite = (movingSymbol == 'P');
        int direction = isWhite ? -1 : 1;
        int startingRow = isWhite ? 6 : 1;

        int rowChange = toRow - fromRow;
        int columnChange = toColumn - fromColumn;
        bool legalMove = false;

        // Move forward one square, or two squares from the starting row.
        if (columnChange == 0 && targetSymbol == '.') {
            if (rowChange == direction) {
                legalMove = true;
            } else if (fromRow == startingRow &&
                       rowChange == 2 * direction &&
                       squares[fromRow + direction][fromColumn].symbol == '.') {
                legalMove = true;
            }
        }

        // Capture an opponent's piece diagonally.
        if ((columnChange == 1 || columnChange == -1) &&
            rowChange == direction &&
            targetSymbol != '.') {
            bool targetIsWhite =
                (targetSymbol >= 'A' && targetSymbol <= 'Z');

            if (targetIsWhite != isWhite) {
                legalMove = true;
            }
        }

        if (!legalMove) {
            return false;
        }

        Piece movingPiece = squares[fromRow][fromColumn];
        squares[fromRow][fromColumn].symbol = '.';
        squares[toRow][toColumn] = movingPiece;

        return true;
    }

    void print() {
        std::cout << "  a b c d e f g h\n";

        for (int row = 0; row < 8; row++) {
            std::cout << 8 - row << " ";

            for (int column = 0; column < 8; column++) {
                std::cout << squares[row][column].symbol << " ";
            }

            std::cout << 8 - row << "\n";
        }

        std::cout << "  a b c d e f g h\n";
    }
};

int main() {
    Board board;
    board.setup();

    if (board.movePiece('e', 2, 'e', 4)) {
        std::cout << "Moved pawn from e2 to e4\n";
    } else {
        std::cout << "That move is not allowed\n";
    }

    board.print();
    return 0;
}